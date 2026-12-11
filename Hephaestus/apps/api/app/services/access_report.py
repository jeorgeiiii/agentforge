"""HIPAA access report (medical pilot item 6; useful for any regulated business).

"Who saw which patient, through which agent, using which AI model?" - one row per read of a SENSITIVE database (marked
sensitive, or with masked columns), built from the tamper-evident audit log:
  data_source.workflow_query  a workflow or AI agent read (Database block, Business objects) - joined to its run:
                              the agent (workflow), who started it and how, the AI model(s) the run used
  data_source.query           a person read in 'Try a query'
Records are named by their ids (patient ids, customer ids ...) - never by values. The audit log is the source, so the
report shows what was logged; its hash chain can be verified on the Audit page.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AuditEventRecord, GraphRecord, RunEventRecord, RunRecord, UserRecord
from .permissions import require

ACTIONS = ("data_source.workflow_query", "data_source.query")
COLUMNS = ["time_utc", "accessed_by", "actor", "started_by", "how_started", "agent_or_workflow", "run_id", "ai_models",
           "database", "via", "record_count", "record_ids", "columns_read", "masked_columns", "unmasked_values",
           "outcome"]
MAX_ROWS = 50_000


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def rows(db: Session, user_id: int | None, workspace_id: int, since: datetime | None = None,
         until: datetime | None = None, record_id: str | None = None) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "operate.audit.view")
    until = until or datetime.now(timezone.utc)
    since = since or until - timedelta(days=30)
    events = db.scalars(select(AuditEventRecord).where(
        AuditEventRecord.workspace_id == workspace_id, AuditEventRecord.action.in_(ACTIONS),
        # created_at is ISO text with fractions of a second: compare on the second, upper bound inclusive
        AuditEventRecord.created_at >= _iso(since), AuditEventRecord.created_at < _iso(until + timedelta(seconds=1)))
        .order_by(AuditEventRecord.id).limit(MAX_ROWS))
    runs: dict[str, dict[str, Any]] = {}
    people: dict[int, str] = {}

    def person(uid: int | None) -> str:
        if not uid:
            return ""
        if uid not in people:
            found = db.get(UserRecord, uid)
            people[uid] = found.email if found else f"user {uid}"
        return people[uid]

    def run_info(workflow_id: str) -> dict[str, Any]:
        if workflow_id not in runs:
            run = db.scalar(select(RunRecord).where(RunRecord.workflow_id == workflow_id)) if workflow_id else None
            if run is None:
                runs[workflow_id] = {}
            else:
                graph = db.get(GraphRecord, run.graph_id)
                models = sorted({str((d or {}).get("model") or "") for d in db.scalars(
                    select(RunEventRecord.data).where(RunEventRecord.run_id == run.id,
                                                      RunEventRecord.type == "llm.call"))} - {""})
                runs[workflow_id] = {"run_id": run.id, "agent": graph.name if graph else f"workflow {run.graph_id}",
                                     "started_by": person(run.started_by), "how": run.trigger_kind,
                                     "models": models}
        return runs[workflow_id]

    out = []
    for event in events:
        details = event.details or {}
        ids = [str(i) for i in details.get("record_ids") or []]
        if record_id and record_id not in ids and not any(i.endswith(f":{record_id}") for i in ids):
            continue
        by_workflow = event.action == "data_source.workflow_query"
        run = run_info(str(details.get("workflow_id") or "")) if by_workflow else {}
        out.append({
            "time_utc": event.created_at, "accessed_by": "AI agent / workflow" if by_workflow else "person",
            "actor": (run.get("agent") or "") if by_workflow else (event.actor_label or person(event.actor_user_id)),
            "started_by": run.get("started_by", "") if by_workflow else (event.actor_label or ""),
            "how_started": run.get("how", ""), "agent_or_workflow": run.get("agent", ""),
            "run_id": run.get("run_id", ""), "ai_models": ", ".join(run.get("models") or []),
            "database": details.get("name", ""), "via": details.get("via", "database"),
            "record_count": details.get("record_count", len(ids)), "record_ids": " ".join(ids),
            "columns_read": " ".join(details.get("columns") or []), "masked_columns": " ".join(details.get("masked") or []),
            "unmasked_values": "yes" if details.get("unmasked") else "no", "outcome": event.outcome,
        })
    return out


FORMULA_START = ("=", "+", "-", "@", "\t", "\r")   # spreadsheet formula guard (an empty cell stays empty)


def to_csv(found: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in found:
        writer.writerow({k: ("'" + v if isinstance(v, str) and v and v[0] in FORMULA_START else v) for k, v in row.items()})
    return buffer.getvalue()
