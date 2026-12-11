"""Consent / opt-out list per workspace (rules in agentforge_core/consent.py).

Privacy: the raw email / phone is never stored. contact_hash = HMAC-SHA256 of the normalised contact with the vault
key, so the list can be matched but not read back or brute-forced from a database copy; contact_hint (••••0199)
lets people recognise entries. Lookups try every vault key (current and previous), so key rotation keeps matching.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentforge_core.consent import STATUSES, check_choice, contact_hint, decide, normalise_contact

from ..models import ContactPreferenceRecord, GraphRecord, RunRecord
from .authz import require_role
from .common import Forbidden, ServiceError, now_utc
from .credentials import _keyring

MAX_CONTACTS = 1000


def _hashes(workspace_id: int, key: str) -> list[str]:
    """[current-key hash, previous-key hashes ...]."""
    current, keys = _keyring()
    ordered = [keys[current]] + [k for kid, k in keys.items() if kid != current]
    return [hmac.new(k, f"contact:{workspace_id}:{key}".encode(), hashlib.sha256).hexdigest() for k in ordered]


def to_dict(entry: ContactPreferenceRecord) -> dict[str, Any]:
    return {"id": entry.id, "contact": entry.contact_hint, "channel": entry.channel, "purpose": entry.purpose,
            "status": entry.status, "source": entry.source, "note": entry.note,
            "updated_at": entry.updated_at.isoformat() if entry.updated_at else None}


def record(db: Session, workspace_id: int, contact: Any, status: str, channel: Any = "any", purpose: Any = "any",
           source: str = "", note: str = "", user_id: int | None = None) -> ContactPreferenceRecord:
    key = normalise_contact(contact)
    if key is None:
        raise ServiceError(f"'{str(contact)[:40]}' is not an email address or phone number.", 422)
    if status not in STATUSES:
        raise ServiceError(f"status must be {' or '.join(STATUSES)}.", 422)
    try:
        channel, purpose, _ = check_choice(channel, purpose if purpose else "any")
    except ValueError as error:
        raise ServiceError(str(error), 422) from error
    hashes = _hashes(workspace_id, key)
    entry = db.scalars(select(ContactPreferenceRecord).where(
        ContactPreferenceRecord.workspace_id == workspace_id, ContactPreferenceRecord.contact_hash.in_(hashes),
        ContactPreferenceRecord.channel == channel, ContactPreferenceRecord.purpose == purpose)).first()
    if entry is None:
        entry = ContactPreferenceRecord(workspace_id=workspace_id, channel=channel, purpose=purpose)
        db.add(entry)
    entry.contact_hash, entry.contact_hint = hashes[0], contact_hint(key)
    entry.status, entry.source, entry.note = status, source[:200], note[:2000]
    entry.updated_by, entry.updated_at = user_id, now_utc()
    db.commit()
    return entry


def check(db: Session, workspace_id: int, contacts: list[Any], channel: Any, purpose: Any, mode: Any) -> list[dict[str, Any]]:
    """One answer per contact, in order: {allowed, reason}. A missing/unusable contact is never allowed."""
    if not isinstance(contacts, list):
        raise ServiceError("contacts must be a list.", 422)
    if len(contacts) > MAX_CONTACTS:
        raise ServiceError(f"{len(contacts)} contacts at once is too many (limit {MAX_CONTACTS}).", 422)
    try:
        channel, purpose, mode = check_choice(channel, purpose, mode)
    except ValueError as error:
        raise ServiceError(str(error), 422) from error
    keys = [normalise_contact(c) for c in contacts]
    by_hash: dict[str, str] = {}
    for key in {k for k in keys if k}:
        for h in _hashes(workspace_id, key):
            by_hash[h] = key
    entries: dict[str, list[dict[str, Any]]] = {}
    if by_hash:
        for row in db.scalars(select(ContactPreferenceRecord).where(
                ContactPreferenceRecord.workspace_id == workspace_id,
                ContactPreferenceRecord.contact_hash.in_(list(by_hash)))):
            entries.setdefault(by_hash[row.contact_hash], []).append(
                {"channel": row.channel, "purpose": row.purpose, "status": row.status, "source": row.source,
                 "updated_at": row.updated_at.isoformat() if row.updated_at else ""})
    answers = []
    for key in keys:
        if key is None:
            answers.append({"allowed": False, "reason": "no usable email or phone"})
            continue
        allowed, reason = decide(entries.get(key, []), channel, purpose, mode)
        answers.append({"allowed": allowed, "reason": reason})
    return answers


def list_entries(db: Session, user_id: int | None, workspace_id: int, contact: str | None = None) -> list[ContactPreferenceRecord]:
    require_role(db, user_id, workspace_id, "viewer")
    query = select(ContactPreferenceRecord).where(ContactPreferenceRecord.workspace_id == workspace_id)
    if contact:
        key = normalise_contact(contact)
        if key is None:
            return []
        query = query.where(ContactPreferenceRecord.contact_hash.in_(_hashes(workspace_id, key)))
    return list(db.scalars(query.order_by(ContactPreferenceRecord.updated_at.desc()).limit(500)))


def workspace_of_run(db: Session, workflow_id: str) -> tuple[int, str]:
    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None or graph.workspace_id is None:
        raise Forbidden("The run is unknown, so it can't use the consent list.")
    return graph.workspace_id, graph.name
