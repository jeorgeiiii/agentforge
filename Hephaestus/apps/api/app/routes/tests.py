"""Auto test questions (step 4): generate from the published Ontology, run against an agent, graded by code.
See services/test_suites.py."""
from typing import Any

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..deps import current_user_id, get_db
from ..rate_limiter import enforce_limit, rate_limit
from ..services import test_suites as svc
from ..services.audit import audit

router = APIRouter(tags=["tests"])
TEST_RUNS_PER_HOUR = 10   # each run starts one agent run per question - this protects the company's AI budget


@router.post("/workspaces/{workspace_id}/tests/generate", dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60))])
async def generate(workspace_id: int, request: Request, payload: dict[str, Any] = Body(default={}),
                   user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body {"budget": 20}: questions from the published Ontology + data, weighted by priority. No AI."""
    suite = await run_in_threadpool(svc.generate_suite, db, user_id, workspace_id, payload.get("budget"))
    audit(request, db, "tests.generate", resource_type="test_suite", resource_id=suite["id"], workspace_id=workspace_id,
          details={"questions": len(suite["questions"]), "by_priority": suite["by_priority"]})
    return suite


@router.get("/workspaces/{workspace_id}/tests")
def list_suites(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.list_suites(db, user_id, workspace_id)


@router.post("/tests/{suite_id}/run")
async def run(suite_id: int, request: Request, payload: dict[str, Any] = Body(...),
              user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Body {"graph_id", "question_ids": [optional subset]}: one normal run per question, graded by code."""
    await enforce_limit(f"user:{user_id}", "test-runs", max_requests=TEST_RUNS_PER_HOUR, window_seconds=3600)
    result = await svc.run_suite(db, user_id, suite_id, payload.get("graph_id"), payload.get("question_ids"))
    audit(request, db, "tests.run", resource_type="test_run", resource_id=result["id"],
          details={"suite_id": suite_id, "graph_id": result["graph_id"], "questions": len(result["results"])})
    return result


@router.get("/test-runs/{test_run_id}")
def report(test_run_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    """Grades runs that finished since the last look; per-priority summary; 'ready' when every critical and high
    question passed. Expected answers and protected values never leave the server."""
    return svc.report(db, user_id, test_run_id)
