"""App builder v1 (PRD A-01, A-07). See services/apps.py and services/app_blocks.py."""
from fastapi import APIRouter, Body, Depends, Request, Response, status
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db
from ..schemas import GraphSharingUpdate, GraphTransfer
from ..services import app_blocks, app_data, apps as svc
from ..rate_limiter import enforce_limit, rate_limit
from ..services.audit import audit

router = APIRouter(tags=["apps"])


def _audit(request: Request, db: Session, action: str, app: dict, **details) -> None:
    audit(request, db, action, resource_type="app", resource_id=app["id"], workspace_id=app["workspace_id"], details=details)


@router.get("/app-block-types")
def block_types():
    return app_blocks.block_types()


@router.get("/workspaces/{workspace_id}/apps")
def list_apps(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.list_apps(db, user_id, workspace_id)


@router.post("/workspaces/{workspace_id}/apps", status_code=status.HTTP_201_CREATED)
def create_app(workspace_id: int, request: Request, payload: dict = Body(...),
               user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    app = svc.create_app(db, user_id, workspace_id, str(payload.get("name") or ""), str(payload.get("slug") or ""),
                         str(payload.get("template") or "blank"))
    _audit(request, db, "app.create", app, name=app["name"], slug=app["slug"], template=str(payload.get("template") or "blank"))
    return app


@router.get("/workspaces/{workspace_id}/live-apps/{slug}")
def live_app(workspace_id: int, slug: str, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.live(db, user_id, workspace_id, slug)


@router.get("/apps/{app_id}")
def get_app(app_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.get_app(db, user_id, app_id)


@router.put("/apps/{app_id}")
def save_app(app_id: int, request: Request, payload: dict = Body(...),
             user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    app = svc.save_draft(db, user_id, app_id, definition=payload.get("definition"),
                         theme=payload["theme"] if "theme" in payload else ..., name=payload.get("name"))
    _audit(request, db, "app.save", app, pages=len(app["draft"]["pages"]))
    return app


@router.delete("/apps/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_app(app_id: int, request: Request, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    app = svc.delete_app(db, user_id, app_id)
    audit(request, db, "app.delete", resource_type="app", resource_id=app.id, workspace_id=app.workspace_id,
          details={"name": app.name})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/apps/{app_id}/publish")
def publish(app_id: int, request: Request, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    record = svc.publish(db, user_id, app_id)
    _audit(request, db, "app.publish", svc.get_app(db, user_id, app_id), version=record.version)
    return {"version": record.version, "created_at": record.created_at}


@router.post("/apps/{app_id}/rollback/{version}")
def rollback(app_id: int, version: int, request: Request, user_id: int | None = Depends(current_user_id),
             db: Session = Depends(get_db)):
    record = svc.rollback(db, user_id, app_id, version)
    _audit(request, db, "app.rollback", svc.get_app(db, user_id, app_id), to_version=version, new_version=record.version)
    return {"version": record.version, "created_at": record.created_at}


@router.get("/apps/{app_id}/logo")
def app_logo(app_id: int, version: str = "live", user_id: int | None = Depends(current_user_id),
             db: Session = Depends(get_db)):
    from ..services.app_theme import logo_response

    return logo_response(db, user_id, app_id, version)


@router.get("/apps/{app_id}/versions")
def versions(app_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.list_versions(db, user_id, app_id)


@router.get("/apps/{app_id}/sharing")
def get_sharing(app_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.sharing_view(db, user_id, app_id)


@router.put("/apps/{app_id}/sharing")
def update_sharing(app_id: int, payload: GraphSharingUpdate, request: Request,
                   user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    view, change = svc.update_sharing(db, user_id, app_id, payload.visibility, [s.model_dump() for s in payload.shares])
    _audit(request, db, "app.share", view, **change)
    return view


@router.post("/apps/{app_id}/transfer")
def transfer(app_id: int, payload: GraphTransfer, request: Request,
             user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    app = svc.transfer(db, user_id, app_id, payload.user_id)
    _audit(request, db, "app.transfer", app, to_user_id=payload.user_id)
    return app


@router.post("/apps/{app_id}/blocks/{block_id}/data", dependencies=[Depends(rate_limit(max_requests=240, window_seconds=60))])
def block_data(app_id: int, block_id: str, request: Request, payload: dict = Body(default={}),
               user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """A block's data, fetched as the viewer. Body: {"version": "live" | "draft"}."""
    version = "draft" if payload.get("version") == "draft" else "live"
    options = {k: payload[k] for k in ("search", "key") if k in payload}
    data, details = app_data.block_data(db, user_id, app_id, block_id, version, options)
    if details is not None:
        app = db.get(app_data.AppRecord, app_id)
        audit(request, db, "app.query_run", resource_type="app", resource_id=app_id, workspace_id=app.workspace_id,
              details=details)
    return data


@router.post("/apps/{app_id}/blocks/{block_id}/action")
async def block_action(app_id: int, block_id: str, payload: dict = Body(...),
                       user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Runs one of the block's ontology actions as the person (at once, or as a request for approval)."""
    await enforce_limit(f"user:{user_id}", "app-actions", max_requests=20, window_seconds=60)
    return app_data.run_block_action(db, user_id, app_id, block_id, payload)


# ------------------------------------------------------------------ agents inside apps (slice 2)

def _version(value) -> str:
    return "draft" if value == "draft" else "live"


@router.get("/apps/{app_id}/blocks/{block_id}/agent")
def block_agent(app_id: int, block_id: str, version: str = "live",
                user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return app_data.agent_info(db, user_id, app_id, block_id, _version(version))


@router.post("/apps/{app_id}/blocks/{block_id}/runs", status_code=status.HTTP_202_ACCEPTED,
             dependencies=[Depends(rate_limit(max_requests=60, window_seconds=60))])
async def start_block_run(app_id: int, block_id: str, request: Request, payload: dict = Body(default={}),
                          user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    if user_id is not None:  # per person, whatever network they share (a whole clinic can sit behind one address)
        await enforce_limit(f"user:{user_id}", "app-agent-runs", max_requests=10, window_seconds=60)
    run, details = await app_data.start_agent_run(db, user_id, app_id, block_id, _version(payload.get("version")), payload)
    app = db.get(app_data.AppRecord, app_id)
    audit(request, db, "app.agent_run", resource_type="app", resource_id=app_id, workspace_id=app.workspace_id,
          details=details)
    return {"run_id": run.id, "status": run.status}


@router.get("/apps/{app_id}/blocks/{block_id}/runs/{run_id}", dependencies=[Depends(rate_limit(max_requests=240, window_seconds=60))])
def read_block_run(app_id: int, block_id: str, run_id: int, version: str = "live",
                   user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return app_data.read_agent_run(db, user_id, app_id, block_id, run_id, _version(version))
