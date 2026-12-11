"""Secret rotation reminders (platform gap 3).

Database logins (read and write passwords, the SSH bastion key) and saved keys (AI keys, tool tokens) should be
changed at least every SECRET_ROTATION_DAYS (default 90). Each secret remembers when it last changed (set only when the
secret itself changes, never on a rename). The daily maintenance job (services/retention.py) creates ONE Inbox task per
overdue secret for the workspace owners - deduplicated while it is open, and it never contains the secret. The
Company data and Saved keys pages show "rotation due" as well.

Temporary logins (cloud IAM / Entra tokens that expire by themselves) are a later step.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import CredentialRecord, DataSourceRecord
from .common import now_utc


def _as_utc(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    from datetime import timezone

    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def is_due(changed_at: Any, now: datetime | None = None) -> bool:
    days = get_settings().secret_rotation_days
    when = _as_utc(changed_at)
    if days <= 0 or when is None:
        return False
    return (now or now_utc()) - when >= timedelta(days=days)


def overdue(db: Session, now: datetime | None = None) -> list[dict[str, Any]]:
    """Every overdue secret: {workspace_id, kind, id, name, changed_at, days}."""
    now = now or now_utc()
    found = []
    sources = db.scalars(select(DataSourceRecord).where(DataSourceRecord.deleted_at.is_(None),
                                                        DataSourceRecord.mode != "provisioned"))
    for source in sources:
        if is_due(source.secrets_changed_at, now):
            found.append({"workspace_id": source.workspace_id, "kind": "data_source", "id": source.id,
                          "name": source.name, "changed_at": source.secrets_changed_at,
                          "days": (now - _as_utc(source.secrets_changed_at)).days, "ssh": bool(source.encrypted_ssh),
                          "write": bool(source.encrypted_write_url)})
    for key in db.scalars(select(CredentialRecord).where(CredentialRecord.workspace_id.is_not(None))):
        if key.type != "oauth2" and is_due(key.secret_changed_at, now):   # oauth tokens refresh themselves
            found.append({"workspace_id": key.workspace_id, "kind": "credential", "id": key.id, "name": key.name,
                          "changed_at": key.secret_changed_at, "days": (now - _as_utc(key.secret_changed_at)).days})
    return found


def _task(item: dict[str, Any]) -> dict[str, Any]:
    if item["kind"] == "data_source":
        parts = ["the database password (ask the DBA to set a new one, then paste the new address on the Company "
                 "data page)"]
        if item.get("write"):
            parts.append("the separate write login")
        if item.get("ssh"):
            parts.append("Hephaestus's SSH key (make a new key, give the new public key to IT, then save)")
        what = "; ".join(parts)
        return {"title": f"Rotate the login of database '{item['name']}'",
                "details": f"Its secrets were last changed {item['days']} days ago. Please change {what}. The old "
                           "ones keep working until you save the new ones.",
                "priority": "high", "assignee": "Workspace owner", "due_in_days": 7,
                "dedupe_key": f"rotate:data_source:{item['id']}"}
    return {"title": f"Rotate the saved key '{item['name']}'",
            "details": f"This key was last changed {item['days']} days ago. Create a new key at the provider, replace "
                       "the secret on the Saved keys page, then revoke the old one at the provider.",
            "priority": "high", "assignee": "Workspace owner", "due_in_days": 7,
            "dedupe_key": f"rotate:credential:{item['id']}"}


def remind(db: Session, now: datetime | None = None, *, dry_run: bool = False) -> int:
    """Creates the Inbox reminders (one per overdue secret, not repeated while open). Returns how many are new."""
    from .tasks import create_tasks

    items = overdue(db, now)
    if dry_run or not items:
        return len(items) if dry_run else 0
    created = 0
    by_workspace: dict[int, list[dict[str, Any]]] = {}
    for item in items:
        by_workspace.setdefault(item["workspace_id"], []).append(_task(item))
    for workspace_id, specs in by_workspace.items():
        for start in range(0, len(specs), 20):
            result = create_tasks(db, workspace_id, specs[start:start + 20], source="Secret rotation reminder")
            created += len(result["created"])
    return created
