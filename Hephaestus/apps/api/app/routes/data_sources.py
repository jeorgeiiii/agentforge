"""Company databases: connect (owners), browse tables, try a query (editors), and the worker's query endpoint.

The database address (with password) never leaves the API: responses show only "postgres · host/db".
"""

from typing import Any

from fastapi import APIRouter, Body, Depends, File, Form, Request, Response, UploadFile, status
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..deps import current_user_id, get_db, require_internal_token
from ..rate_limiter import rate_limit
from ..services import data_sources as svc
from ..services.audit import audit
from ..services.authz import get_user_role_in_workspace
from ..services.common import ServiceError

router = APIRouter(tags=["data-sources"])
internal_router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal_token)],
                            include_in_schema=False)


def _audit(request: Request | None, db: Session, action: str, record, outcome: str = "success", **details) -> None:
    audit(request, db, action, resource_type="data_source", resource_id=record.id, workspace_id=record.workspace_id,
          details={"name": record.name, **details}, outcome=outcome)


@router.get("/workspaces/{workspace_id}/data-sources")
def list_sources(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return [svc.source_to_dict(r) for r in svc.list_sources(db, user_id, workspace_id)]


@router.post("/workspaces/{workspace_id}/data-sources", status_code=status.HTTP_201_CREATED)
async def create_source(workspace_id: int, request: Request, payload: dict[str, Any] = Body(...),
                        user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body: {"name", "url", "description", "max_rows"}. Tests the connection first (owners only)."""
    record = await run_in_threadpool(
        svc.create_source, db, user_id, workspace_id, name=str(payload.get("name") or ""),
        url=str(payload.get("url") or ""), description=str(payload.get("description") or ""),
        max_rows=payload.get("max_rows", 200), ssh=payload.get("ssh"))
    _audit(request, db, "data_source.create", record, kind=record.kind, via_ssh=bool(record.encrypted_ssh))
    return svc.source_to_dict(record)


@router.patch("/data-sources/{source_id}")
async def update_source(source_id: int, request: Request, payload: dict[str, Any] = Body(...),
                        user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    record = await run_in_threadpool(svc.update_source, db, user_id, source_id, payload)
    _audit(request, db, "data_source.update", record, fields=sorted(k for k in payload if k != "url"),
           address_changed=bool(payload.get("url")),
           **({"ssh": "removed" if not payload["ssh"] else ("new key" if payload["ssh"].get("key_token") else "changed")}
              if "ssh" in payload and isinstance(payload["ssh"], (dict, type(None))) else {}))
    return svc.source_to_dict(record)


@router.delete("/data-sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(source_id: int, request: Request, payload: dict[str, Any] | None = Body(None),
                        user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """A Hephaestus store needs {"confirm_name": "<its name>"}; it stops at once and is purged after the
    workspace's restore window. A connected database is only disconnected (its data is the company's)."""
    record = await run_in_threadpool(svc.delete_source, db, user_id, source_id, (payload or {}).get("confirm_name"))
    _audit(request, db, "data_store.delete" if record.mode == "provisioned" else "data_source.delete", record)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ stores Hephaestus provisions

@router.get("/data-stores/capabilities")
def store_capabilities(user_id: int | None = Depends(current_user_id)):
    """Which kinds of store this server can create (PostgreSQL needs the admin connection)."""
    from ..services.data_stores import capabilities

    return capabilities()


@router.post("/workspaces/{workspace_id}/data-stores", status_code=status.HTTP_201_CREATED)
async def create_store(workspace_id: int, request: Request, payload: dict[str, Any] = Body(...),
                       user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body: {"kind": "postgres"|"duckdb", "name", "description"}. Owners only."""
    from ..services.data_stores import create_store as create

    record = await run_in_threadpool(create, db, user_id, workspace_id, kind=str(payload.get("kind") or ""),
                                     name=str(payload.get("name") or ""),
                                     description=str(payload.get("description") or ""))
    _audit(request, db, "data_store.create", record, kind=record.kind)
    return svc.source_to_dict(record)


@router.post("/data-sources/{source_id}/import", dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60))])
async def import_file(source_id: int, request: Request, file: UploadFile = File(...), table: str = Form(""),
                      mode: str = Form("create"), sheet: str = Form(""),
                      user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """A CSV, Excel or Parquet file into a Hephaestus store: a new table, a replaced one, or added rows."""
    from ..config import get_settings
    from ..services.store_import import import_file as load

    limit = get_settings().data_stores_max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise ServiceError(f"Keep a file under {limit // (1024 * 1024)} MB; split larger ones.", 413)
    record = svc.get_source(db, user_id, source_id, "owner")
    result = await run_in_threadpool(load, db, user_id, record.id, data=data, filename=file.filename or "file",
                                     table=table, mode=mode, sheet=sheet or None)
    _audit(request, db, "data_store.import", record, table=result["table"], rows=result["rows"], mode=result["mode"],
           columns=len(result["columns"]))
    return result


@router.post("/workspaces/{workspace_id}/data-sources/ssh-key", dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60))])
def new_ssh_key(workspace_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                db: Session = Depends(get_db)):
    """A new key pair for reaching a database through the company's SSH bastion: the PUBLIC key goes to their IT
    (bastion ~/.ssh/authorized_keys); the private key stays with Hephaestus, encrypted, inside an opaque token that is
    sent back when the database is saved (valid 1 hour). The private key is never shown."""
    from ..services.permissions import require
    from ..services.tunnels import generate_key_token

    require(db, user_id, workspace_id, "build.data.manage")
    audit(request, db, "data_source.ssh_key", resource_type="workspace", resource_id=workspace_id,
          workspace_id=workspace_id, details={"action": "generated"})
    return generate_key_token()


@router.post("/data-sources/{source_id}/test")
async def test_source(source_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                      db: Session = Depends(get_db)):
    """Re-reads the table list. A failure is reported in last_error (not as an HTTP error)."""
    record = svc.get_source(db, user_id, source_id, "editor")
    record = await run_in_threadpool(svc.refresh_schema, db, record)
    _audit(request, db, "data_source.test", record, ok=record.last_error is None)
    return svc.source_to_dict(record)


@router.get("/business-concepts")
def business_concepts():
    """The standard concepts a data dictionary maps (for the Company data page)."""
    from agentforge_core.business_concepts import describe_concepts

    return describe_concepts()


@router.get("/data-sources/{source_id}/schema")
def schema(source_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    record = svc.get_source(db, user_id, source_id, "viewer")
    return record.schema_cache or {"tables": []}


@router.get("/data-sources/{source_id}/changes")
def changes(source_id: int, limit: int = 100, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Change history of 'Update records' for this database (newest first)."""
    from sqlalchemy import select

    from ..models import RecordChangeRecord
    from ..services.data_writes import change_to_dict

    record = svc.get_source(db, user_id, source_id, "editor")
    rows = db.scalars(select(RecordChangeRecord).where(RecordChangeRecord.data_source_id == record.id)
                      .order_by(RecordChangeRecord.id.desc()).limit(max(1, min(limit, 500))))
    return [change_to_dict(r) for r in rows]


@router.post("/data-sources/{source_id}/query", dependencies=[Depends(rate_limit(max_requests=30, window_seconds=60))])
async def try_query(source_id: int, request: Request, payload: dict[str, Any] = Body(...),
                    user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """'Try a query' box on the Company data page (editors). Body: {"sql", "params"}."""
    record = svc.get_source(db, user_id, source_id, "editor")
    role = get_user_role_in_workspace(db, user_id, record.workspace_id)
    unmasked = role in ((record.dictionary or {}).get("unmasked_roles") or [])
    sql = str(payload.get("sql") or "")
    try:
        result = await run_in_threadpool(svc.run_query, record, sql, payload.get("params"), unmasked=unmasked)
    except ServiceError as error:
        if svc.access_details(record, sql, {"columns": [], "rows": [], "row_count": 0}):
            _audit(request, db, "data_source.query", record, outcome="failure", reason=error.message[:300], sql=sql[:1000])
        raise
    access = svc.access_details(record, sql, result, by="person", role=role)
    _audit(request, db, "data_source.query", record, **(access or {"rows": result["row_count"], "sql_chars": len(sql)}))
    return result


# ------------------------------------------------------------------ worker


@internal_router.post("/data-sources/{source_id}/run")
async def run_for_workflow(source_id: int, payload: dict[str, Any] = Body(...), workflow_id: str = "",
                           db: Session = Depends(get_db)):
    """The 'Company database' block / agent tool. Body: {"action": "query"|"list_tables"|"describe_table",
    "sql", "params", "table", "max_rows"}. The run's workspace must own the database."""
    record = svc.check_source_for_run(db, source_id, workflow_id)
    action = payload.get("action") or "query"
    only = payload.get("tables")
    if only is not None and not (isinstance(only, list) and all(isinstance(t, str) for t in only)):
        raise ServiceError('tables must be a list of table names, e.g. ["receipts", "invoices"].', 422)
    concepts = payload.get("concepts")
    if concepts is not None and not (isinstance(concepts, list) and all(isinstance(c, str) for c in concepts)):
        raise ServiceError('concepts must be a list like ["customer_payment", "invoice"].', 422)
    if action == "list_tables":
        return svc.describe_tables(record, only=only, concepts=concepts)
    if action == "describe_table":
        return svc.describe_tables(record, str(payload.get("table") or ""), only=only, concepts=concepts)
    if action != "query":
        raise ServiceError(f"Unknown action '{action}'.", 422)
    params = payload.get("params")
    if params is not None and not isinstance(params, dict):
        raise ServiceError("params must be an object like {\"email\": \"ada@example.com\"}.", 422)
    max_rows = payload.get("max_rows")
    sql = str(payload.get("sql") or "")
    try:   # AI agents never write queries: only SQL a person saved in this workflow may run
        svc.check_query_was_written_by_a_person(db, workflow_id, sql)
    except ServiceError as error:
        _audit(None, db, "data_source.workflow_query", record, outcome="failure", reason=error.message[:200],
               sql=sql[:500], workflow_id=workflow_id)
        raise
    result = await run_in_threadpool(svc.run_query, record, sql, params,
                                     int(max_rows) if isinstance(max_rows, int) else None)
    access = svc.access_details(record, sql, result, by="workflow", workflow_id=workflow_id)
    if access:  # sensitive databases: every read by a workflow / AI agent is in the audit log
        _audit(None, db, "data_source.workflow_query", record, **access)
    return result


@internal_router.post("/data-sources/{source_id}/write")
async def write_for_workflow(source_id: int, payload: dict[str, Any] = Body(...), workflow_id: str = "",
                             db: Session = Depends(get_db)):
    """'Update records' block. Body: {"action": "preview" | "apply", "operation": "update" | "insert", "table",
    "rows": [...], "block_id", "expected": <the preview, optional>}. See services/data_writes.py."""
    from ..services import data_writes

    record = svc.check_source_for_run(db, source_id, workflow_id)
    try:  # AI agents only read: a write must come from a fixed 'Update records' step of the saved workflow
        svc.check_write_is_a_workflow_step(db, workflow_id, str(payload.get("block_id") or ""))
    except ServiceError as error:
        _audit(None, db, "data_source.write", record, outcome="failure", reason=error.message[:300],
               block_id=str(payload.get("block_id") or "")[:200], workflow_id=workflow_id)
        raise
    action = payload.get("action") or "preview"
    operation, table, rows = str(payload.get("operation") or ""), str(payload.get("table") or ""), payload.get("rows")
    if action == "preview":
        return await run_in_threadpool(data_writes.plan, record, operation, table, rows)
    if action != "apply":
        raise ServiceError("action must be preview or apply.", 422)
    try:
        result = await run_in_threadpool(data_writes.apply, db, record, workflow_id, str(payload.get("block_id") or ""),
                                         operation, table, rows, payload.get("expected"))
    except ServiceError as error:
        _audit(None, db, "data_source.write", record, outcome="failure", table=table, operation=operation,
               reason=error.message[:300], workflow_id=workflow_id)
        raise
    if result["applied"]:  # a retry or a no-op changed nothing - nothing to log
        _audit(None, db, "data_source.write", record, table=result["table"], operation=operation,
               applied=result["applied"], record_keys=result["record_keys"][:50], approved_by=result["approved_by"],
               workflow_id=workflow_id)
    return result


@router.post("/data-sources/{source_id}/discover", dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60))])
async def discover_source(source_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                          db: Session = Depends(get_db)):
    """Step 3a: the database's real structure - tables, columns, keys, links, row counts, suggested masks. Code only,
    read-only connection; saves nothing."""
    from ..services.discovery import discover

    report = await run_in_threadpool(discover, db, user_id, source_id)
    record = svc.get_source(db, user_id, source_id, "editor")
    _audit(request, db, "data_source.discover", record, tables=len(report["tables"]), links=len(report["links"]))
    return report
