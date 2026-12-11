"""Agentic OS: fleet view, runs across agents, kill switch. See services/fleet.py."""
from fastapi import APIRouter, Body, Depends, Query, Request
from sqlalchemy.orm import Session

from ..deps import current_user_id, get_db
from ..config import get_settings
from ..services import fleet as svc
from ..services import registry
from ..services.audit import audit

router = APIRouter(tags=["fleet"])


@router.get("/workspaces/{workspace_id}/fleet")
def fleet(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.fleet(db, user_id, workspace_id)


@router.get("/workspaces/{workspace_id}/runs")
def runs(workspace_id: int, limit: int = Query(default=100, ge=1, le=500),
         user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.runs_across_agents(db, user_id, workspace_id, limit)


@router.post("/graphs/{graph_id}/pause")
async def pause_agent(graph_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                      db: Session = Depends(get_db)):
    result = await svc.pause_graph(db, user_id, graph_id)
    audit(request, db, "graph.pause", resource_type="graph", resource_id=graph_id,
          workspace_id=result["workspace_id"], details={"stopped_runs": result["stopped_runs"]})
    return result


@router.post("/graphs/{graph_id}/resume")
def resume_agent(graph_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                 db: Session = Depends(get_db)):
    result = svc.resume_graph(db, user_id, graph_id)
    audit(request, db, "graph.resume", resource_type="graph", resource_id=graph_id, workspace_id=result["workspace_id"])
    return result


@router.post("/workspaces/{workspace_id}/pause-agents")
async def pause_all(workspace_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                    db: Session = Depends(get_db)):
    result = await svc.pause_workspace(db, user_id, workspace_id)
    audit(request, db, "workspace.agents_pause", resource_type="workspace", resource_id=workspace_id,
          workspace_id=workspace_id, details={"stopped_runs": result["stopped_runs"]})
    return result


@router.post("/workspaces/{workspace_id}/resume-agents")
def resume_all(workspace_id: int, request: Request, user_id: int | None = Depends(current_user_id),
               db: Session = Depends(get_db)):
    result = svc.resume_workspace(db, user_id, workspace_id)
    audit(request, db, "workspace.agents_resume", resource_type="workspace", resource_id=workspace_id,
          workspace_id=workspace_id)
    return result


# ------------------------------------------------------------ agent registry and cards (PRD R-05)


@router.get("/workspaces/{workspace_id}/registry")
def agent_registry(workspace_id: int, include_drafts: bool = False,
                   user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return registry.registry(db, user_id, workspace_id, include_drafts)


@router.get("/graphs/{graph_id}/card")
def agent_card(graph_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return registry.get_card(db, user_id, graph_id)


@router.put("/graphs/{graph_id}/card")
def update_agent_card(graph_id: int, request: Request, payload: dict = Body(...),
                      user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    card = registry.update_card(db, user_id, graph_id, payload)
    audit(request, db, "graph.card_update", resource_type="graph", resource_id=graph_id, workspace_id=card["workspace_id"],
          details={"skills": len(card["skills"]), "tags": card["tags"]})
    return card


@router.get("/graphs/{graph_id}/card/a2a")
def agent_card_a2a(graph_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return registry.a2a_card(db, user_id, graph_id, get_settings().public_base_url or "")
