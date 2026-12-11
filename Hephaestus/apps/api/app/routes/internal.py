"""Endpoints only the worker calls (guarded by X-Internal-Token)."""

import json
from typing import Any

from fastapi import APIRouter, Body, Depends, Request, Response
from sqlalchemy.orm import Session

from ..deps import get_db, require_internal_token
from ..config import get_settings
from ..services import credentials, events, files, memory, quotas, runs, triggers
from ..services.common import ServiceError

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal_token)], include_in_schema=False)


@router.post("/runs/{workflow_id}/checkpoint")
def checkpoint(workflow_id: str, state: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    run = runs.checkpoint_state(db, workflow_id, state)
    return {"run_id": run.id, "status": run.status}


@router.post("/runs/{workflow_id}/events")
def events_append(workflow_id: str, payload: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    """Events-only delivery (agents flush these live; sub-agents tag them with their source)."""
    run = runs.run_by_workflow_id(db, workflow_id)
    added = events.ingest_events(db, run, payload.get("events") or [], source=str(payload.get("source") or ""))
    return {"added": added}


@router.get("/quota/llm")
def llm_quota(workflow_id: str, db: Session = Depends(get_db)):
    """Worker asks before each LLM call: may this run spend more tokens right now?"""
    return quotas.check_llm_quota(db, workflow_id)


@router.post("/files")
async def file_store(request: Request, db: Session = Depends(get_db)):
    """Worker stores bytes a node produced. Headers: X-File-Name, X-File-Mime, X-Workflow-Id. Returns the $file ref."""
    limit = get_settings().max_file_bytes
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > limit:
            raise ServiceError(f"File is larger than the {limit // (1024 * 1024)} MB limit.", 413)
    workspace_id, graph_id, run_id = files.resolve_run_context(db, request.headers.get("x-workflow-id", ""))
    record = files.upload_file(db, None, data=data, name=request.headers.get("x-file-name", "file"),
                               mime=request.headers.get("x-file-mime"), workspace_id=workspace_id,
                               graph_id=graph_id, run_id=run_id, check_access=False)
    return files.file_ref(record)


@router.get("/files/{file_id}")
def file_bytes(file_id: str, workflow_id: str = "", db: Session = Depends(get_db)):
    """Worker reads a file a node references - only files of the same workspace as the run."""
    record = db.get(files.FileRecord, file_id)
    workspace_id, _, _ = files.resolve_run_context(db, workflow_id)
    if record is None or (workflow_id and record.workspace_id != workspace_id):
        raise ServiceError("File not found.", 404)
    return Response(files.read_file_bytes(record), media_type=record.mime,
                    headers={"X-File-Name": record.name.encode("ascii", "replace").decode()})


@router.get("/credentials/{credential_id}")
async def credential(credential_id: int, workflow_id: str | None = None, db: Session = Depends(get_db)):
    """Decrypted key for the worker. workflow_id = the run asking; the key must be in that run's workspace."""
    credentials.check_credential_for_run(db, credential_id, workflow_id)
    value = credentials.get_credential(db, credential_id)
    if value["type"] == "oauth2" and credentials.oauth_token_needs_refresh(value["data"]):
        record = await credentials.refresh_oauth_token(db, credential_id)
        value["data"] = json.loads(credentials.decrypt_value(record.encrypted_data))
    return value


@router.get("/memory/{key}")
def memory_load(key: str, limit: int = 20, db: Session = Depends(get_db)):
    """{"summary": str|None, "covers_until": id, "messages": [{id, role, content}]}"""
    return memory.load_memory(db, key, limit)


@router.post("/memory/{key}")
def memory_append(key: str, payload: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    """Body: {"messages": [...], "meta": {"graph_id", "scope", "session_id"}}"""
    return {"added": memory.append_memory(db, key, payload.get("messages") or [], payload.get("meta"))}


@router.post("/memory/{key}/summary")
def memory_summary(key: str, payload: dict[str, Any] = Body(...), db: Session = Depends(get_db)):
    """Body: {"content": str, "covers_until": message id, "meta": {...}}"""
    memory.save_summary(db, key, str(payload.get("content") or ""), int(payload.get("covers_until") or 0), payload.get("meta"))
    return {"ok": True}


@router.post("/triggers/{trigger_id}/fire")
async def fire(trigger_id: int, db: Session = Depends(get_db)):
    run = await triggers.handle_schedule_fire(db, trigger_id)
    return {"run_id": run.id, "workflow_id": run.workflow_id}


@router.post("/access-log")
def access_log(payload: dict[str, Any] = Body(...), workflow_id: str = "", db: Session = Depends(get_db)):
    """A workflow read sensitive data from an outside system (e.g. an EHR over FHIR): record who/what/whose in the
    run's workspace audit log - column names and record ids only, never the values."""
    from ..models import GraphRecord, RunRecord
    from ..services.audit import audit
    from ..services.common import Forbidden

    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None:
        raise Forbidden("The run is unknown, so its data access can't be recorded.")
    allowed = ("source", "action", "what", "columns", "masked", "rows", "record_ids", "record_count", "requests")
    details = {k: payload[k] for k in allowed if k in payload}
    audit(None, db, "data.external_read", resource_type="external_data", resource_id=str(payload.get("source", ""))[:200],
          workspace_id=graph.workspace_id, details={**details, "by": "workflow", "workflow": graph.name,
                                                    "run_id": run.id})
    return {"ok": True}


# ---------------------------------------------------------------- Route to agent (worker only)

def _routing_run(db: Session, workflow_id: str):
    from ..models import GraphRecord, RunRecord

    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None or graph.workspace_id is None:
        raise ServiceError("The routing run is unknown.", 403)
    return run, graph


@router.get("/router/candidates")
def router_candidates(workflow_id: str = "", tags: str = "", db: Session = Depends(get_db)):
    """The fixed list the routing run may pick from (its own workspace, published, not paused, has a purpose)."""
    from ..services.registry import router_candidates as candidates

    _, graph = _routing_run(db, workflow_id)
    return {"candidates": candidates(db, graph.workspace_id, [t for t in tags.split(",") if t.strip()], graph.id)}


@router.post("/router/prepare")
def router_prepare(request: Request, payload: dict[str, Any] = Body(...), workflow_id: str = "",
                   db: Session = Depends(get_db)):
    """Body {graph_id, input, depth, tags, confidence, reason}. Re-checks the pick against the candidate list, then
    prepares the chosen agent's run with every normal run check. Returns the child run's workflow payload."""
    from agentforge_core.agent_rules import MAX_ROUTER_DEPTH

    from ..models import GraphRecord
    from ..services.audit import audit
    from ..services.registry import router_candidates as candidates

    parent, graph = _routing_run(db, workflow_id)
    depth = int(payload.get("depth") or 1)
    if depth > MAX_ROUTER_DEPTH:
        raise ServiceError(f"Routing stopped: an agent may be routed at most {MAX_ROUTER_DEPTH} times in a row.", 422)
    tags = payload.get("tags") if isinstance(payload.get("tags"), list) else []
    allowed = {c["id"] for c in candidates(db, graph.workspace_id, tags, graph.id)}
    try:
        chosen_id = int(payload.get("graph_id"))
    except (TypeError, ValueError):
        chosen_id = None
    if chosen_id not in allowed:
        raise ServiceError("That agent is not one this front desk may route to.", 403)
    chosen = db.get(GraphRecord, chosen_id)
    run_input = payload.get("input") if isinstance(payload.get("input"), dict) else {}
    child, child_payload = runs.prepare_run(
        db, chosen, run_input, check_access=False, trigger_kind="router", use_published=True,
        run_meta={"router_depth": depth, "routed_from_run_id": parent.id})
    audit(request, db, "run.routed", resource_type="run", resource_id=child.id, workspace_id=graph.workspace_id,
          details={"from_run_id": parent.id, "from_graph_id": graph.id, "to_graph_id": chosen.id,
                   "agent": chosen.name, "confidence": str(payload.get("confidence") or "")[:10],
                   "reason": str(payload.get("reason") or "")[:300]})
    return {"run_id": child.id, "workflow_id": child.workflow_id, "payload": child_payload}
