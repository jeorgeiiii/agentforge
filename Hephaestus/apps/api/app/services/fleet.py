"""Agentic OS fleet controls: the fleet view (PRD R-18), runs across agents, and the kill switch (R-12).

Pausing an agent (or every agent in a workspace) stops new runs from any trigger - manual, schedule, webhook,
chat - and cancels the runs that are still going; Temporal stops them at the next step. Resuming undoes the pause.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import GraphRecord, RunRecord, UserRecord, WorkspaceRecord
from .authz import can_user_edit_graph, graph_access
from .permissions import can, require
from .common import Forbidden, NotFound, ServiceError, now_utc

ACTIVE_STATUSES = ("queued", "running", "paused", "waiting")
WINDOW_DAYS = 7


def check_not_paused(db: Session, graph: GraphRecord) -> None:
    """Called before every run starts."""
    if graph.paused_at is not None:
        raise ServiceError("This agent is paused. Resume it in Operate > Fleet to run it again.", 423)
    if graph.workspace_id is not None:
        workspace = db.get(WorkspaceRecord, graph.workspace_id)
        if workspace is not None and workspace.agents_paused_at is not None:
            raise ServiceError("All agents in this workspace are paused. A workspace owner can resume them.", 423)


def _workspace(db: Session, workspace_id: int) -> WorkspaceRecord:
    workspace = db.get(WorkspaceRecord, workspace_id)
    if workspace is None or workspace.deleted_at is not None:
        raise NotFound("Workspace not found.")
    return workspace


def _graph(db: Session, graph_id: int) -> GraphRecord:
    graph = db.get(GraphRecord, graph_id)
    if graph is None or graph.deleted_at is not None:
        raise NotFound("Agent not found.")
    return graph


async def _stop_active_runs(db: Session, graph_ids: list[int]) -> int:
    """Cancel the runs still going for these agents. Returns how many were asked to stop."""
    if not graph_ids:
        return 0
    from .runs import get_temporal_client, release_connection   # runs imports this module

    runs = list(db.scalars(select(RunRecord).where(RunRecord.graph_id.in_(graph_ids),
                                                   RunRecord.status.in_(ACTIVE_STATUSES))))
    if not runs:
        return 0
    workflow_ids = [run.workflow_id for run in runs]
    for run in runs:
        run.status = "cancelling"
    db.commit()
    release_connection(db)
    client = await get_temporal_client()
    for workflow_id in workflow_ids:
        try:
            await client.get_workflow_handle(workflow_id).cancel()
        except Exception:  # an already-finished workflow is fine; the reconcile job settles its status
            pass
    return len(workflow_ids)


async def pause_graph(db: Session, user_id: int | None, graph_id: int) -> dict[str, Any]:
    graph = _graph(db, graph_id)
    if not (can_user_edit_graph(db, user_id, graph) or can(db, user_id, graph.workspace_id, "operate.fleet.pause")):
        raise Forbidden("You cannot pause this agent.")
    if graph.paused_at is None:
        graph.paused_at = now_utc()
        db.commit()
    stopped = await _stop_active_runs(db, [graph.id])
    return {"graph_id": graph.id, "workspace_id": graph.workspace_id, "paused": True, "stopped_runs": stopped}


def resume_graph(db: Session, user_id: int | None, graph_id: int) -> dict[str, Any]:
    graph = _graph(db, graph_id)
    if not (can_user_edit_graph(db, user_id, graph) or can(db, user_id, graph.workspace_id, "operate.fleet.pause")):
        raise Forbidden("You cannot resume this agent.")
    graph.paused_at = None
    db.commit()
    return {"graph_id": graph.id, "workspace_id": graph.workspace_id, "paused": False}


def _workspace_graph_ids(db: Session, workspace_id: int) -> list[int]:
    return list(db.scalars(select(GraphRecord.id).where(GraphRecord.workspace_id == workspace_id,
                                                         GraphRecord.deleted_at.is_(None))))


async def pause_workspace(db: Session, user_id: int | None, workspace_id: int) -> dict[str, Any]:
    require(db, user_id, workspace_id, "operate.fleet.pause")
    workspace = _workspace(db, workspace_id)
    if workspace.agents_paused_at is None:
        workspace.agents_paused_at = now_utc()
        db.commit()
    stopped = await _stop_active_runs(db, _workspace_graph_ids(db, workspace_id))
    return {"workspace_id": workspace_id, "workspace_paused": True, "stopped_runs": stopped}


def resume_workspace(db: Session, user_id: int | None, workspace_id: int) -> dict[str, Any]:
    require(db, user_id, workspace_id, "operate.fleet.pause")
    workspace = _workspace(db, workspace_id)
    workspace.agents_paused_at = None
    db.commit()
    return {"workspace_id": workspace_id, "workspace_paused": False}


def fleet(db: Session, user_id: int | None, workspace_id: int) -> dict[str, Any]:
    """Every agent in the workspace with status, last run, runs and error rate over 7 days, and cost."""
    require(db, user_id, workspace_id, "operate.fleet.view")
    workspace = _workspace(db, workspace_id)
    graphs = list(db.scalars(select(GraphRecord).where(GraphRecord.workspace_id == workspace_id,
                                                       GraphRecord.deleted_at.is_(None)).order_by(GraphRecord.name)))
    access = {g.id: graph_access(db, user_id, g) for g in graphs}
    graphs = [g for g in graphs if access[g.id] is not None]  # private agents stay private (PRD V-02)
    owners = {u.id: u for u in db.scalars(select(UserRecord).where(UserRecord.id.in_({g.owner_id for g in graphs if g.owner_id})))}
    since = now_utc() - timedelta(days=WINDOW_DAYS)
    ids = [g.id for g in graphs]
    recent = list(db.scalars(select(RunRecord).where(RunRecord.graph_id.in_(ids), RunRecord.created_at >= since))) if ids else []
    cost = _cost_by_graph(db, [r.id for r in recent])
    stats: dict[int, dict[str, Any]] = {g.id: {"runs": 0, "failed": 0, "cost": 0.0} for g in graphs}
    for run in recent:
        stats[run.graph_id]["runs"] += 1
        stats[run.graph_id]["failed"] += run.status == "failed"
        stats[run.graph_id]["cost"] += cost.get(run.id, 0.0)
    agents = []
    for graph in graphs:
        last = db.scalar(select(RunRecord).where(RunRecord.graph_id == graph.id)
                         .order_by(RunRecord.created_at.desc(), RunRecord.id.desc()).limit(1))
        s = stats[graph.id]
        agents.append({
            "id": graph.id, "name": graph.name,
            "status": "paused" if graph.paused_at or workspace.agents_paused_at else (
                "live" if graph.published_version else "draft"),
            "paused": graph.paused_at is not None,
            "published_version": graph.published_version, "active_triggers": graph.is_active,
            "runs_7d": s["runs"], "failed_7d": s["failed"],
            "error_rate": round(s["failed"] / s["runs"], 3) if s["runs"] else None,
            "cost_7d_usd": round(s["cost"], 6),
            "last_run": {"id": last.id, "status": last.status, "at": last.created_at} if last else None,
            "updated_at": graph.updated_at,
            "owner": ({"id": graph.owner_id, "name": owners[graph.owner_id].name or owners[graph.owner_id].email.split("@")[0],
                       "email": owners[graph.owner_id].email} if graph.owner_id in owners else None),
            "visibility": graph.visibility,
            "my_access": access[graph.id],
        })
    return {"workspace_id": workspace_id, "workspace_paused": workspace.agents_paused_at is not None,
            "window_days": WINDOW_DAYS, "agents": agents}


def _cost_by_graph(db: Session, run_ids: list[int]) -> dict[int, float]:
    if not run_ids:
        return {}
    from ..models import RunEventRecord
    totals: dict[int, float] = {}
    for event in db.scalars(select(RunEventRecord).where(RunEventRecord.run_id.in_(run_ids),
                                                         RunEventRecord.type == "llm.call")):
        totals[event.run_id] = totals.get(event.run_id, 0.0) + float((event.data or {}).get("cost_usd") or 0)
    return totals


def runs_across_agents(db: Session, user_id: int | None, workspace_id: int, limit: int = 100) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "operate.runs.view")
    rows = db.execute(
        select(RunRecord, GraphRecord.name).join(GraphRecord, GraphRecord.id == RunRecord.graph_id)
        .where(GraphRecord.workspace_id == workspace_id, GraphRecord.deleted_at.is_(None))
        .order_by(RunRecord.created_at.desc(), RunRecord.id.desc()).limit(max(1, min(limit, 500)))
    ).all()
    visible: dict[int, bool] = {}
    for run, _ in rows:
        if run.graph_id not in visible:
            visible[run.graph_id] = graph_access(db, user_id, run.graph) is not None
    rows = [(run, name) for run, name in rows if visible[run.graph_id]]
    return [{"id": run.id, "graph_id": run.graph_id, "graph_name": name, "status": run.status,
             "trigger_kind": run.trigger_kind, "created_at": run.created_at, "finished_at": run.finished_at,
             "error": (run.error or "")[:300] or None} for run, name in rows]
