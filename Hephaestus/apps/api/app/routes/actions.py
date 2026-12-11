"""Ontology actions waiting for an approver (services/actions.py). Running actions happens from apps."""
from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db
from ..services import actions as svc

router = APIRouter(tags=["actions"])


@router.get("/workspaces/{workspace_id}/action-requests")
def list_requests(workspace_id: int, status: str | None = None, user_id: int | None = Depends(current_user_id),
                  db: Session = Depends(get_db)):
    return svc.list_requests(db, user_id, workspace_id, status)


@router.get("/action-requests/{request_id}")
def get_request(request_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.get_request(db, user_id, request_id)


@router.post("/action-requests/{request_id}/approve")
def approve(request_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.approve(db, user_id, request_id)


@router.post("/action-requests/{request_id}/reject")
def reject(request_id: int, payload: dict = Body(default={}), user_id: int | None = Depends(current_user_id),
           db: Session = Depends(get_db)):
    return svc.reject(db, user_id, request_id, payload.get("reason"))
