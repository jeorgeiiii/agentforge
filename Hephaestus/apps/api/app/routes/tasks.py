"""Tasks inbox (people) and the worker's 'Create task' endpoint."""

from typing import Any

from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db, require_internal_token
from ..services import tasks as svc
from ..services.audit import audit
from ..services.common import ServiceError

router = APIRouter(tags=["tasks"])
internal_router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal_token)],
                            include_in_schema=False)


@router.get("/workspaces/{workspace_id}/tasks")
def list_tasks(workspace_id: int, status: str = "active", assignee: str = "",
               user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """status: active (open + in progress, default) | all | open | in_progress | done | cancelled."""
    return [svc.task_to_dict(t) for t in svc.list_tasks(db, user_id, workspace_id, status=status,
                                                         assignee=assignee or None)]


@router.post("/workspaces/{workspace_id}/tasks", status_code=status.HTTP_201_CREATED)
def create_task(workspace_id: int, request: Request, payload: dict[str, Any] = Body(...),
                user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    task = svc.create_task_by_person(db, user_id, workspace_id, payload)
    audit(request, db, "task.create", resource_type="task", resource_id=task.id, workspace_id=workspace_id,
          details={"title": task.title})
    return svc.task_to_dict(task)


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, request: Request, payload: dict[str, Any] = Body(...),
                user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    task = svc.update_task(db, user_id, task_id, payload)
    audit(request, db, "task.update", resource_type="task", resource_id=task.id, workspace_id=task.workspace_id,
          details={"changed": sorted(payload), "status": task.status})
    return svc.task_to_dict(task)


@internal_router.post("/tasks")
def create_for_workflow(payload: dict[str, Any] = Body(...), workflow_id: str = "", db: Session = Depends(get_db)):
    """The 'Create task' block / agent tool. Body: {"tasks": [{title, details, priority, assignee, due_at |
    due_in_days, dedupe_key, data}]}. Tasks go to the run's own workspace."""
    tasks = payload.get("tasks")
    if not isinstance(tasks, list):
        raise ServiceError("Send {\"tasks\": [...]}.", 422)
    return svc.create_tasks_for_run(db, workflow_id, tasks)
