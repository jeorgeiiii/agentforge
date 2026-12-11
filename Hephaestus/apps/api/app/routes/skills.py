"""Skills page API: the workspace's SKILL.md files - list, write, import / export the standard file."""

from typing import Any

from fastapi import APIRouter, Body, Depends, Request, Response, status
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db
from ..services import skills as svc
from ..services.audit import audit

router = APIRouter(tags=["skills"])


def _audit(request: Request, db: Session, action: str, record, **details) -> None:
    audit(request, db, action, resource_type="skill", resource_id=record.id, workspace_id=record.workspace_id,
          details={"name": record.name, **details})


@router.get("/workspaces/{workspace_id}/skills")
def list_skills(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return [svc.to_dict(r, body=False) for r in svc.list_skills(db, user_id, workspace_id)]


@router.post("/workspaces/{workspace_id}/skills", status_code=status.HTTP_201_CREATED)
def create_skill(workspace_id: int, request: Request, payload: dict[str, Any] = Body(...),
                 user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body {"name", "description", "body"} - or {"skill_md": "<file text>", "replace"?: true} to import a SKILL.md."""
    if isinstance(payload.get("skill_md"), str):
        record = svc.import_skill_md(db, user_id, workspace_id, payload["skill_md"], replace=bool(payload.get("replace")))
        _audit(request, db, "skill.import", record)
    else:
        record = svc.create_skill(db, user_id, workspace_id, name=payload.get("name"),
                                  description=payload.get("description"), body=payload.get("body"))
        _audit(request, db, "skill.create", record)
    return svc.to_dict(record)


@router.get("/skills/{skill_id}")
def get_skill(skill_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.to_dict(svc.get_skill(db, user_id, skill_id))


@router.patch("/skills/{skill_id}")
def update_skill(skill_id: int, request: Request, payload: dict[str, Any] = Body(...),
                 user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    record = svc.update_skill(db, user_id, skill_id, {k: payload[k] for k in ("name", "description", "body") if k in payload})
    _audit(request, db, "skill.update", record)
    return svc.to_dict(record)


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(skill_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                 db: Session = Depends(get_db)):
    record = svc.delete_skill(db, user_id, skill_id)
    _audit(request, db, "skill.delete", record)
    return Response(status_code=204)


@router.get("/skills/{skill_id}/SKILL.md")
def export_skill(skill_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    filename, text = svc.export_skill_md(db, user_id, skill_id)
    return Response(text, media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
