"""AI calls outside workflow runs (platform gaps 4 + 5): the editor assistant and AI proposals.

Every such call is checked against the workspace's token limits BEFORE it is made, and its tokens are recorded AFTER
(ai_usage table) so they count toward the same limits as workflow runs (services/quotas.py). Only counts are stored -
never prompts, answers or keys.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AiUsageRecord, WorkspaceRecord
from .common import ServiceError, now_utc


def tokens_since(db: Session, workspace_id: int | None, seconds: int) -> int:
    if workspace_id is None:
        return 0
    since = now_utc() - timedelta(seconds=seconds)
    total = db.scalar(select(func.coalesce(func.sum(AiUsageRecord.input_tokens + AiUsageRecord.output_tokens), 0))
                      .where(AiUsageRecord.workspace_id == workspace_id, AiUsageRecord.created_at >= since))
    return int(total or 0)


def check_quota(db: Session, workspace_id: int) -> None:
    """Refuse a new AI call when the workspace's token limit is used up (runs + assistant + proposals together)."""
    from .quotas import _tokens_since, effective_limits

    limits = effective_limits(db.get(WorkspaceRecord, workspace_id))
    for key, seconds, label in (("tokens_per_minute", 60, "per-minute"), ("tokens_per_day", 86_400, "daily")):
        if limits.get(key):
            used = _tokens_since(db, workspace_id, seconds)
            if used >= limits[key]:
                raise ServiceError(f"This workspace's {label} AI token limit is used up ({used}/{limits[key]}). "
                                   "Try again later or ask an owner to raise it.", 429)


def record(db: Session, workspace_id: int, user_id: int | None, source: str, model: str, usage: dict[str, Any] | None) -> None:
    usage = usage or {}
    tokens_in = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    tokens_out = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    db.add(AiUsageRecord(workspace_id=workspace_id, user_id=user_id, source=source[:40], model=str(model or "")[:200],
                         input_tokens=tokens_in, output_tokens=tokens_out, created_at=now_utc()))
    db.commit()
