"""Consent / opt-out list (people) + the worker's check / record endpoints + industry packs listing."""

from typing import Any

from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db, require_internal_token
from ..services import consent as svc
from ..services.audit import audit
from ..services.authz import require_role
from ..services.common import ServiceError

router = APIRouter(tags=["consent"])
internal_router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal_token)],
                            include_in_schema=False)


@router.get("/packs")
def packs():
    """Industry packs: role templates + the business concepts they need + suggested dictionary settings."""
    from agentforge_core.role_templates import describe_packs

    return describe_packs()


@router.get("/workspaces/{workspace_id}/contact-preferences")
def list_preferences(workspace_id: int, contact: str = "", user_id: int | None = Depends(current_user_id),
                     db: Session = Depends(get_db)):
    return [svc.to_dict(e) for e in svc.list_entries(db, user_id, workspace_id, contact or None)]


@router.post("/workspaces/{workspace_id}/contact-preferences", status_code=status.HTTP_201_CREATED)
def set_preference(workspace_id: int, request: Request, payload: dict[str, Any] = Body(...),
                   user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body: {contact, status: opted_out | consented, channel, purpose, note}. Editors (e.g. a customer phoned in)."""
    require_role(db, user_id, workspace_id, "editor")
    entry = svc.record(db, workspace_id, payload.get("contact"), str(payload.get("status") or ""),
                       payload.get("channel") or "any", payload.get("purpose") or "any", "added by hand",
                       str(payload.get("note") or ""), user_id)
    audit(request, db, f"consent.{entry.status}", resource_type="contact", resource_id=entry.id,
          workspace_id=workspace_id, details={"contact": entry.contact_hint, "channel": entry.channel,
                                              "purpose": entry.purpose})
    return svc.to_dict(entry)


@internal_router.post("/consent/check")
def check_for_workflow(payload: dict[str, Any] = Body(...), workflow_id: str = "", db: Session = Depends(get_db)):
    """Body: {contacts: [...], channel, purpose, mode} -> [{allowed, reason}] in the same order."""
    workspace_id, _ = svc.workspace_of_run(db, workflow_id)
    return {"answers": svc.check(db, workspace_id, payload.get("contacts") or [], payload.get("channel"),
                                 payload.get("purpose"), payload.get("mode"))}


@internal_router.post("/consent/record")
def record_for_workflow(payload: dict[str, Any] = Body(...), workflow_id: str = "", db: Session = Depends(get_db)):
    """Body: {entries: [{contact, status, channel, purpose, note}]} - e.g. 'STOP' replies found by a workflow."""
    workspace_id, graph_name = svc.workspace_of_run(db, workflow_id)
    entries = payload.get("entries")
    if not isinstance(entries, list) or len(entries) > svc.MAX_CONTACTS:
        raise ServiceError(f"entries must be a list of at most {svc.MAX_CONTACTS}.", 422)
    saved = []
    for item in entries:
        item = item if isinstance(item, dict) else {}
        entry = svc.record(db, workspace_id, item.get("contact"), str(item.get("status") or ""),
                           item.get("channel") or "any", item.get("purpose") or "any",
                           str(item.get("source") or f"workflow: {graph_name}"), str(item.get("note") or ""))
        audit(None, db, f"consent.{entry.status}", resource_type="contact", resource_id=entry.id,
              workspace_id=workspace_id, details={"contact": entry.contact_hint, "channel": entry.channel,
                                                  "source": entry.source})
        saved.append(svc.to_dict(entry))
    return {"saved": saved}
