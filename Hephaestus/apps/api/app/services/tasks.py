"""Task / work queue: follow-ups for people or roles, made by workflows or people, worked on in the Tasks inbox.

Workflows create tasks through the worker-only endpoint (the 'Create task' block or an agent's tool); the run's
workspace owns them. A task with a dedupe_key is not added twice while an earlier one is still open - so a daily
"unreviewed critical results" workflow keeps ONE task per result, not one per day.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from ..models import GraphRecord, RunRecord, TaskRecord

from .permissions import require
from .common import Forbidden, NotFound, ServiceError, now_utc

PRIORITIES = ("urgent", "high", "normal", "low")
STATUSES = ("open", "in_progress", "done", "cancelled")
ACTIVE = ("open", "in_progress")
MAX_TASKS_PER_CALL = 200
MAX_LIST = 500


def task_to_dict(task: TaskRecord) -> dict[str, Any]:
    def iso(value):
        return value.isoformat() if value else None
    return {"id": task.id, "workspace_id": task.workspace_id, "title": task.title, "details": task.details,
            "priority": task.priority, "status": task.status, "assignee": task.assignee, "due_at": iso(task.due_at),
            "dedupe_key": task.dedupe_key, "data": task.data or {}, "source": task.source, "graph_id": task.graph_id,
            "run_id": task.run_id, "note": task.note, "completed_at": iso(task.completed_at),
            "completed_by": task.completed_by, "created_at": iso(task.created_at), "updated_at": iso(task.updated_at)}


def _due(spec: dict[str, Any]) -> dt.datetime | None:
    if spec.get("due_at"):
        try:
            moment = dt.datetime.fromisoformat(str(spec["due_at"]).replace("Z", "+00:00"))
        except ValueError as error:
            raise ServiceError(f"due_at must be a date/time like 2026-11-20T17:00:00+00:00 (got {spec['due_at']!r}).",
                               422) from error
        return moment if moment.tzinfo else moment.replace(tzinfo=dt.timezone.utc)
    days = spec.get("due_in_days")
    if days in (None, ""):
        return None
    try:
        return now_utc() + dt.timedelta(days=float(days))
    except (TypeError, ValueError) as error:
        raise ServiceError(f"due_in_days must be a number (got {days!r}).", 422) from error


def _clean(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict):
        raise ServiceError("Each task must be an object with at least a title.", 422)
    title = str(spec.get("title") or "").strip()
    if not title:
        raise ServiceError("A task needs a title (what should be done).", 422)
    priority = str(spec.get("priority") or "normal").lower()
    if priority not in PRIORITIES:
        raise ServiceError(f"priority must be one of {', '.join(PRIORITIES)} (got {priority!r}).", 422)
    data = spec.get("data")
    if data is not None and not isinstance(data, dict):
        raise ServiceError("data must be an object, e.g. {\"result_id\": 123}.", 422)
    key = str(spec.get("dedupe_key") or "").strip()[:200] or None
    return {"title": title[:300], "details": str(spec.get("details") or "")[:10000], "priority": priority,
            "assignee": str(spec.get("assignee") or "").strip()[:200], "due_at": _due(spec), "dedupe_key": key,
            "data": data}


def create_tasks(db: Session, workspace_id: int, specs: list[Any], *, source: str = "", graph_id: int | None = None,
                 run_id: int | None = None) -> dict[str, Any]:
    if not isinstance(specs, list) or not specs:
        raise ServiceError("Send a list of tasks.", 422)
    if len(specs) > MAX_TASKS_PER_CALL:
        raise ServiceError(f"{len(specs)} tasks at once is too many (limit {MAX_TASKS_PER_CALL}).", 422)
    cleaned = [_clean(spec) for spec in specs]  # all valid, or none are saved
    created, existing = [], []
    for spec in cleaned:
        if spec["dedupe_key"]:
            same = db.scalars(select(TaskRecord).where(
                TaskRecord.workspace_id == workspace_id, TaskRecord.dedupe_key == spec["dedupe_key"],
                TaskRecord.status.in_(ACTIVE))).first()
            if same is not None:
                existing.append(same)
                continue
        task = TaskRecord(workspace_id=workspace_id, source=source[:200], graph_id=graph_id, run_id=run_id, **spec)
        db.add(task)
        created.append(task)
    db.commit()
    return {"created": [task_to_dict(t) for t in created], "already_open": [task_to_dict(t) for t in existing],
            "text": f"{len(created)} task(s) created" + (f", {len(existing)} already open" if existing else "")}


def create_tasks_for_run(db: Session, workflow_id: str, specs: list[Any]) -> dict[str, Any]:
    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None or graph.workspace_id is None:
        raise Forbidden("The run is unknown, so it can't create tasks.")
    return create_tasks(db, graph.workspace_id, specs, source=graph.name, graph_id=graph.id, run_id=run.id)


def list_tasks(db: Session, user_id: int | None, workspace_id: int, *, status: str | None = None,
               assignee: str | None = None) -> list[TaskRecord]:
    require(db, user_id, workspace_id, "operate.tasks.view")
    query = select(TaskRecord).where(TaskRecord.workspace_id == workspace_id)
    if status == "active" or not status:
        query = query.where(TaskRecord.status.in_(ACTIVE))
    elif status != "all":
        if status not in STATUSES:
            raise ServiceError(f"status must be active, all or one of {', '.join(STATUSES)}.", 422)
        query = query.where(TaskRecord.status == status)
    if assignee:
        query = query.where(TaskRecord.assignee.ilike(assignee.strip()))
    rank = case({p: i for i, p in enumerate(PRIORITIES)}, value=TaskRecord.priority, else_=len(PRIORITIES))
    # most urgent first, then the earliest due date (no date last), then the oldest
    query = query.order_by(rank, TaskRecord.due_at.is_(None), TaskRecord.due_at, TaskRecord.created_at)
    return list(db.scalars(query.limit(MAX_LIST)))


def create_task_by_person(db: Session, user_id: int | None, workspace_id: int, spec: Any) -> TaskRecord:
    require(db, user_id, workspace_id, "operate.tasks.manage")
    result = create_tasks(db, workspace_id, [{**(spec or {}), "dedupe_key": None}], source="added by hand")
    return db.get(TaskRecord, result["created"][0]["id"])


def update_task(db: Session, user_id: int | None, task_id: int, changes: dict[str, Any]) -> TaskRecord:
    task = db.get(TaskRecord, task_id)
    if task is None:
        raise NotFound("Task not found.")
    require(db, user_id, task.workspace_id, "operate.tasks.manage")
    allowed = {"status", "assignee", "priority", "due_at", "note", "title", "details"}
    unknown = set(changes) - allowed
    if unknown:
        raise ServiceError(f"Can't change {sorted(unknown)}; you can change {sorted(allowed)}.", 422)
    if "status" in changes:
        status = str(changes["status"])
        if status not in STATUSES:
            raise ServiceError(f"status must be one of {', '.join(STATUSES)}.", 422)
        if status in ("done", "cancelled") and task.status not in ("done", "cancelled"):
            task.completed_at, task.completed_by = now_utc(), user_id
        elif status in ACTIVE:
            task.completed_at, task.completed_by = None, None
        task.status = status
    if "priority" in changes:
        if changes["priority"] not in PRIORITIES:
            raise ServiceError(f"priority must be one of {', '.join(PRIORITIES)}.", 422)
        task.priority = changes["priority"]
    if "due_at" in changes:
        task.due_at = _due({"due_at": changes["due_at"]}) if changes["due_at"] else None
    if "title" in changes:
        if not str(changes["title"] or "").strip():
            raise ServiceError("A task needs a title.", 422)
        task.title = str(changes["title"]).strip()[:300]
    for field, limit in (("assignee", 200), ("note", 10000), ("details", 10000)):
        if field in changes:
            setattr(task, field, str(changes[field] or "")[:limit])
    db.commit()
    return task
