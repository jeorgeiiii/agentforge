"""Ontology (spec part 3, slice 3a): the workspace's business model. See services/ontology.py."""
from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db
from ..services import ontology as svc
from ..rate_limiter import enforce_limit, rate_limit
from ..services.audit import audit
from starlette.concurrency import run_in_threadpool

router = APIRouter(tags=["ontology"])
AI_PROPOSALS_PER_HOUR = 5


def _audit(request: Request, db: Session, action: str, workspace_id: int, **details) -> None:
    audit(request, db, action, resource_type="ontology", resource_id=workspace_id, workspace_id=workspace_id,
          details=details)


@router.get("/workspaces/{workspace_id}/ontology")
def get_ontology(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.view(db, user_id, workspace_id)


@router.put("/workspaces/{workspace_id}/ontology")
def save_ontology(workspace_id: int, request: Request, payload: dict = Body(...),
                  user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body: {"draft": {...}, "base_updated_at": <updated_at you loaded>}; 409 if someone saved in between."""
    result = svc.save_draft(db, user_id, workspace_id, payload.get("draft"), payload.get("base_updated_at"))
    _audit(request, db, "ontology.save", workspace_id, types=len(result["draft"]["types"]))
    return result


@router.post("/workspaces/{workspace_id}/ontology/publish")
def publish_ontology(workspace_id: int, request: Request, payload: dict = Body(default={}),
                     user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    result = svc.publish(db, user_id, workspace_id, payload.get("base_updated_at"))
    _audit(request, db, "ontology.publish", workspace_id, version=result["published_version"])
    return result


@router.get("/workspaces/{workspace_id}/ontology/versions")
def ontology_versions(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.versions(db, user_id, workspace_id)


@router.get("/workspaces/{workspace_id}/ontology/export.okf.zip")
def export_ontology(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    from fastapi import Response

    return Response(svc.export_okf(db, user_id, workspace_id), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="ontology.okf.zip"'})


@router.post("/workspaces/{workspace_id}/ontology/rollback/{version}")
def rollback_ontology(workspace_id: int, version: int, request: Request, user_id: int | None = Depends(current_user_id),
                      db: Session = Depends(get_db)):
    result = svc.rollback(db, user_id, workspace_id, version)
    _audit(request, db, "ontology.rollback", workspace_id, to=version, version=result["published_version"])
    return result


# ------------------------------------------------------------------ object requests

from ..deps import require_internal_token  # noqa: E402
from ..rate_limiter import rate_limit  # noqa: E402
from ..services import objects  # noqa: E402
from ..services.common import Forbidden  # noqa: E402
from ..services.permissions import require  # noqa: E402

internal_router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal_token)],
                            include_in_schema=False)


@router.post("/workspaces/{workspace_id}/ontology/try",
             dependencies=[Depends(rate_limit(max_requests=30, window_seconds=60))])
def try_request(workspace_id: int, request: Request, payload: dict = Body(...),
                user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """The editor's "Try it": any published type, values masked as an agent would see them."""
    require(db, user_id, workspace_id, "build.data.write")
    definition = svc.published_definition(db, svc.ensure_for_workspace(db, workspace_id)) or {"types": {}}
    result = objects.run_request(db, workspace_id, payload.get("request"), list(definition["types"]))
    _audit(request, db, "ontology.try", workspace_id, type=result["type"], rows=result.get("row_count"),
           source=result.get("source"))
    return result


@internal_router.post("/ontology/objects")
def run_for_workflow(request: Request, workflow_id: str, payload: dict = Body(...), db: Session = Depends(get_db)):
    """The Objects block: only the types it was built with, only in the run's own workspace."""
    from ..services.files import resolve_run_context

    workspace_id, _, _ = resolve_run_context(db, workflow_id or "")
    if workspace_id is None:
        raise Forbidden("The run is unknown, so it can't read business objects.")
    from ..services.data_sources import access_details

    reads: list = []
    result = objects.run_request(db, workspace_id, payload.get("request"), payload.get("types") or [], reads)
    audit(request, db, "ontology.objects", resource_type="ontology", resource_id=workspace_id,
          workspace_id=workspace_id, details={"type": result["type"], "rows": result.get("row_count"),
                                              "source": result.get("source"), "by": "workflow", "run": workflow_id})
    for record, sql, raw in reads:  # sensitive databases: every read by a workflow / AI agent, as for the Database block
        access = access_details(record, sql, raw, by="workflow", workflow_id=workflow_id, via="objects")
        if access:
            audit(None, db, "data_source.workflow_query", resource_type="data_source", resource_id=record.id,
                  workspace_id=record.workspace_id, details={"name": record.name, **access})
    return result


@router.get("/workspaces/{workspace_id}/ontology/graph/status")
def graph_status(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    from ..services import graph_sync
    from ..services.helix import get_store

    require(db, user_id, workspace_id, "build.data.view")
    return {**graph_sync.status(db, workspace_id), "enabled": get_store() is not None}


@router.post("/workspaces/{workspace_id}/ontology/graph/sync", status_code=202,
             dependencies=[Depends(rate_limit(max_requests=2, window_seconds=60))])
def graph_sync_now(workspace_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                   db: Session = Depends(get_db)):
    from ..services import graph_sync
    from ..services.helix import require_store

    require(db, user_id, workspace_id, "build.ontology.edit")
    require_store()
    graph_sync.schedule(workspace_id)
    _audit(request, db, "ontology.graph_sync", workspace_id)
    return {"status": "running"}


@router.post("/workspaces/{workspace_id}/ontology/graph/explore",
             dependencies=[Depends(rate_limit(max_requests=60, window_seconds=60))])
def graph_explore(workspace_id: int, request: Request, payload: dict = Body(...),
                  user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Explore: masked like an agent's read; audited without values."""
    from ..services import graph_sync

    require(db, user_id, workspace_id, "build.data.view")
    result = graph_sync.explore(db, workspace_id, payload)
    _audit(request, db, "ontology.explore", workspace_id, type=result.get("type"),
           mode="text" if payload.get("text") else "key",
           rows=result.get("row_count", 1 if result.get("record") else 0))
    return result


@router.post("/workspaces/{workspace_id}/ontology/proposal",
             dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60))])
async def propose_ontology(workspace_id: int, request: Request, payload: dict = Body(...),
                           user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body {"data_source_id"}: read the database's structure (code only) and propose types, keys, links and masks.
    Saves nothing - the person adds what they approve to the draft, then publishes."""
    ai = payload.get("ai") if isinstance(payload.get("ai"), dict) else None   # optional: {"credential_id", "model"}
    if ai:  # AI calls cost the company money: at most AI_PROPOSALS_PER_HOUR per workspace
        await enforce_limit(f"workspace:{workspace_id}", "ontology-ai-proposal", max_requests=AI_PROPOSALS_PER_HOUR,
                            window_seconds=3600)
    result = await run_in_threadpool(svc.propose_from_database, db, user_id, workspace_id,
                                     payload.get("data_source_id"), ai)
    used = result.get("ai")
    _audit(request, db, "ontology.propose", workspace_id, data_source_id=result["report"]["data_source_id"],
           types=len(result["proposal"]["types"]), links=len(result["proposal"]["links"]),
           **({"ai": {"model": used["model"], "applied": len(used["applied"]), "ignored": len(used["ignored"]),
                      "tokens": used["tokens"], "credential_id": ai.get("credential_id")}} if used else {}))
    return result
