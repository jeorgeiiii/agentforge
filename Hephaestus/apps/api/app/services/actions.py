"""Actions (ontology slice 3b): the approved ways to change business objects, defined on the Ontology page.

    run      -> the action's fixed values plus the person's inputs become one Update records proposal (preview:
                before -> after). An action without approval is written at once; one with approval becomes a
                request (with the preview) and an Inbox task for approvers.
    approve  -> by someone with apps.actions.approve: the records are re-read and must still match the preview;
                written once (idempotency key action:<request>), the task is closed.
Writing reuses data_writes (history, one transaction, masked before/after). Values are checked against the
property's type; a person can fill only the action's inputs, never its fixed values or the key.
"""

from __future__ import annotations

import datetime as dt
import json
import secrets
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import ActionRequestRecord, DataSourceRecord, TaskRecord
from .common import Forbidden, NotFound, ServiceError, now_utc
from .permissions import require

MAX_TEXT = 4000


def _coerce(prop: str, kind: str, value: Any) -> Any:
    if value is None or value == "":
        return None
    if isinstance(value, (dict, list)):
        raise ServiceError(f"'{prop}' must be a single value.", 422)
    try:
        if kind == "number":
            number = float(value)
            return int(number) if number.is_integer() else number
        if kind == "boolean":
            if isinstance(value, bool):
                return value
            if str(value).lower() in ("true", "yes", "1"):
                return True
            if str(value).lower() in ("false", "no", "0"):
                return False
            raise ValueError
        if kind == "date":
            return dt.date.fromisoformat(str(value)[:10]).isoformat()
        if kind == "datetime":
            return dt.datetime.fromisoformat(str(value)).isoformat()
    except (TypeError, ValueError) as error:
        raise ServiceError(f"'{prop}' must be a {kind}.", 422) from error
    text = str(value)
    if len(text) > MAX_TEXT:
        raise ServiceError(f"'{prop}' is too long (keep it under {MAX_TEXT} characters).", 422)
    return value if kind == "id" and isinstance(value, (int, float)) else text


def _resolve(db: Session, workspace_id: int, type_name: str, action_name: str):
    from .objects import _published

    definition = _published(db, workspace_id)
    entry = (definition.get("types") or {}).get(type_name)
    if entry is None:
        raise ServiceError(f"There is no object type called '{type_name}'.", 422)
    action = next((a for a in entry.get("actions") or [] if a["name"] == action_name), None)
    if action is None:
        names = ", ".join(a["name"] for a in entry.get("actions") or []) or "none"
        raise ServiceError(f"'{type_name}' has no action '{action_name}'. Its actions: {names}.", 422)
    for mapping in entry.get("mappings") or []:
        record = db.get(DataSourceRecord, mapping["data_source_id"])
        if record is not None and record.deleted_at is None and record.workspace_id == workspace_id:
            return entry, action, record, mapping
    raise ServiceError(f"'{type_name}' is not in any database, so it can't be changed.", 422)


def proposal_for(db: Session, workspace_id: int, type_name: str, action_name: str, key: Any,
                 inputs: Any) -> tuple[dict, dict, dict, DataSourceRecord, dict]:
    """(entry, action, proposal, record, mapping): the Update records proposal for one run of an action (nothing
    is changed). Refuses anything the action doesn't allow, and records the type's mapping doesn't include."""
    from . import objects
    from .data_writes import plan

    entry, action, record, mapping = _resolve(db, workspace_id, type_name, action_name)
    inputs = inputs or {}
    if not isinstance(inputs, dict):
        raise ServiceError("inputs must be property: value.", 422)
    allowed = {i["property"]: i for i in action["inputs"]}
    extra = [p for p in inputs if p not in allowed]
    if extra:
        raise ServiceError(f"'{extra[0]}' can't be filled in for '{action['label']}'. "
                           f"It takes: {', '.join(allowed) or 'nothing'}.", 422)
    values: dict[str, Any] = {}
    for prop, spec in allowed.items():
        value = _coerce(prop, entry["properties"][prop]["type"], inputs.get(prop))
        if value is None and spec["required"]:
            raise ServiceError(f"Fill in '{prop}' for '{action['label']}'.", 422)
        if value is not None:
            values[prop] = value
    values.update(action["set"])  # fixed values always win
    row = {mapping["columns"][prop]: value for prop, value in values.items()}
    if action["kind"] == "update":
        if key in (None, "") or isinstance(key, (dict, list)):
            raise ServiceError(f"Say which {type_name} (key) '{action['label']}' is for.", 422)
        row[mapping["columns"][entry["key"]]] = key
        # only records of this type: the mapping's row filter applies to changes as it does to reads
        found = objects._find(db, workspace_id, objects._published(db, workspace_id), type_name,
                              objects._key_filter(entry, type_name, key), None, 1, [type_name], raw=True)
        if not found["rows"]:
            raise ServiceError(f"There is no {type_name} {key}.", 422)
    proposal = plan(record, "update" if action["kind"] == "update" else "insert", mapping["table"], [row])
    if proposal["problems"]:
        raise ServiceError("Nothing was changed: " + "; ".join(proposal["problems"][:5]), 422)
    return entry, action, proposal, record, mapping


def _shown(entry: dict, mapping: dict, record: DataSourceRecord, key: Any, inputs: dict) -> tuple[Any, dict]:
    """The key and inputs as people may see them: masked like the properties they fill."""
    from agentforge_core.masking import mask_rows

    from .data_sources import parse_today
    from .objects import property_masks

    masks = property_masks(entry, mapping, record)
    today = parse_today(record.dictionary or {})
    view = [dict(inputs)]
    mask_rows(view, masks, today)
    if not entry.get("key") or key is None:
        return key, view[0]
    key_view = [{entry["key"]: key}]
    mask_rows(key_view, masks, today)
    return key_view[0][entry["key"]], view[0]


def _same_plan(proposal: dict, preview: dict) -> bool:
    """The write is the one the approver saw: same table, operation, records, columns and new values."""
    shown = preview.get("shown") or {}
    if (proposal["table"], proposal["operation"]) != (shown.get("table"), shown.get("operation")):
        return False

    def sig(changes: list) -> str:
        return json.dumps([[c.get("record_key") if c.get("operation") == "update" else None, sorted(c["changed"]),
                            {k: (c.get("after") or {}).get(k) for k in c["changed"]}] for c in changes],
                          sort_keys=True, default=str)
    return sig(proposal["changes"]) == sig(preview.get("check") or [])


def request_to_dict(request: ActionRequestRecord) -> dict[str, Any]:
    return {"id": request.id, "workspace_id": request.workspace_id, "app_id": request.app_id,
            "object_type": request.object_type, "action": request.action, "label": request.label,
            # people see the masked preview only; the unmasked copy is for the approval check and never leaves
            # the key and inputs are shown masked, like the preview (older requests show no inputs)
            "key": _shown_part(request, "key", request.record_key), "inputs": _shown_part(request, "inputs", {}),
            "preview": {k: v for k, v in ((request.preview or {}).get("shown") or {}).items()
                        if k not in ("key", "inputs")},
            "status": request.status,
            "requested_by": request.requested_by, "decided_by": request.decided_by, "decided_at": request.decided_at,
            "reason": request.reason, "error": request.error, "task_id": request.task_id,
            "created_at": request.created_at}


def _shown_part(request: ActionRequestRecord, part: str, default: Any) -> Any:
    shown = (request.preview or {}).get("shown") or {}
    return shown[part] if part in shown else default


def run(db: Session, user_id: int | None, workspace_id: int, type_name: str, action_name: str, key: Any,
        inputs: Any, *, app_id: int | None = None) -> dict[str, Any]:
    from .data_writes import _masked, write_changes

    require(db, user_id, workspace_id, "apps.actions.run")
    entry, action, proposal, record, mapping = proposal_for(db, workspace_id, type_name, action_name, key, inputs)
    shown_key, shown_inputs = _shown(entry, mapping, record, key, inputs or {})
    if not proposal["changes"]:
        return {"status": "unchanged", "text": f"Nothing to change: {type_name} {key} is already like that."}
    if not action["approval"]:
        result = write_changes(db, record, proposal, idempotency_prefix=f"action-now:{secrets.token_hex(8)}",
                               approved_by=None)
        _audit(db, user_id, workspace_id, "action.run", type=type_name, action=action_name, key=shown_key, app=app_id,
               table=proposal["table"], records=result["applied"])
        return {"status": "applied", "text": f"{action['label']}: done.", "result": result}
    preview = {"table": proposal["table"], "operation": proposal["operation"],
               "changes": [{**c, "before": _masked(record, c["before"]), "after": _masked(record, c["after"])}
                           for c in proposal["changes"]], "key": shown_key, "inputs": shown_inputs}
    # the unmasked preview is what approval compares against; people see the masked copy
    request = ActionRequestRecord(workspace_id=workspace_id, app_id=app_id, object_type=type_name, action=action_name,
                                  label=action["label"], record_key=None if key is None else str(key),
                                  inputs=inputs or {}, preview={"shown": preview, "check": proposal["changes"]},
                                  requested_by=user_id)
    db.add(request)
    db.flush()
    task = TaskRecord(workspace_id=workspace_id, title=f"Approve: {action['label']} for {type_name} "
                                                       f"{'' if shown_key is None else shown_key}".strip()[:300],
                      details=f"Requested from an app. Open the request to see the change before you approve.",
                      priority="normal", status="open", assignee="Approvers", source="Ontology action",
                      dedupe_key=f"action-request:{request.id}", data={"action_request_id": request.id})
    db.add(task)
    db.flush()
    request.task_id = task.id
    db.commit()
    _audit(db, user_id, workspace_id, "action.request", type=type_name, action=action_name, key=shown_key,
           app=app_id, request=request.id)
    return {"status": "pending", "request_id": request.id,
            "preview": {k: v for k, v in preview.items() if k not in ("key", "inputs")},
            "text": f"{action['label']}: sent for approval."}


def _audit(db: Session, user_id: int | None, workspace_id: int, event: str, **details: Any) -> None:
    from ..models import UserRecord
    from .audit import Actor, record_audit_event

    user = db.get(UserRecord, user_id) if user_id else None
    outcome = details.pop("outcome", "success")
    record_audit_event(db, Actor(user_id, "user" if user else "anonymous", user.email if user else ""), event,
                       outcome=outcome, resource_type="ontology_action",
                       resource_id=str(details.get("request") or details.get("action") or ""),
                       workspace_id=workspace_id, details={k: v for k, v in details.items() if v is not None})


def _load(db: Session, user_id: int | None, request_id: int) -> ActionRequestRecord:
    request = db.get(ActionRequestRecord, request_id)
    if request is None:
        raise NotFound("Request not found.")
    from .authz import get_user_role_in_workspace

    if get_user_role_in_workspace(db, user_id, request.workspace_id) is None:
        raise NotFound("Request not found.")
    require(db, user_id, request.workspace_id, "apps.actions.approve")
    return request


def _close_task(db: Session, request: ActionRequestRecord, status: str, user_id: int | None, note: str) -> None:
    task = db.get(TaskRecord, request.task_id) if request.task_id else None
    if task is not None and task.status in ("open", "in_progress"):
        task.status, task.note, task.completed_at, task.completed_by = status, note[:2000], now_utc(), user_id


def approve(db: Session, user_id: int | None, request_id: int) -> dict[str, Any]:
    from .data_writes import check_expected, write_changes

    request = _load(db, user_id, request_id)
    _claim(db, request, "applying")  # one decision at a time: a second approve or a reject now gets 409
    try:
        _, _, proposal, record, _ = proposal_for(db, request.workspace_id, request.object_type, request.action,
                                                 _key_value(request), request.inputs)
        check_expected(proposal, {"changes": request.preview.get("check") or []})
        if not _same_plan(proposal, request.preview):
            raise ServiceError(f"Nothing was changed: '{request.label}' was edited after this request was made, so "
                               "it would now change something other than what you were shown. Ask again.", 409)
        result = write_changes(db, record, proposal, idempotency_prefix=f"action:{request.id}", approved_by=user_id)
    except ServiceError as error:  # e.g. the record changed since the preview: the requester asks again
        request.status, request.error = "failed", error.message
        request.decided_by, request.decided_at = user_id, now_utc()
        _close_task(db, request, "cancelled", user_id, f"Could not be applied: {error.message}")
        db.commit()
        _audit(db, user_id, request.workspace_id, "action.approve", request=request.id, outcome="failed",
               error=error.message)
        raise
    except Exception:  # unexpected: the request can be decided again (history entries stop a double write)
        db.rollback()
        request.status = "pending"
        db.commit()
        raise
    request.status, request.decided_by, request.decided_at, request.error = "applied", user_id, now_utc(), None
    _close_task(db, request, "done", user_id, f"Approved and applied: {result['text']}")
    db.commit()
    _audit(db, user_id, request.workspace_id, "action.approve", request=request.id, type=request.object_type,
           action=request.action, key=_shown_part(request, "key", None), records=result["applied"])
    return request_to_dict(request)


def _claim(db: Session, request: ActionRequestRecord, status: str) -> None:
    """Moves a pending request on, atomically: only one decision wins."""
    moved = db.execute(update(ActionRequestRecord)
                       .where(ActionRequestRecord.id == request.id, ActionRequestRecord.status == "pending")
                       .values(status=status)).rowcount
    db.commit()
    db.refresh(request)
    if not moved:
        state = "being applied" if request.status == "applying" else request.status
        raise ServiceError(f"This request is already {state}.", 409)


def _key_value(request: ActionRequestRecord) -> Any:
    """The key as it was given (numbers stay numbers, for databases that compare types strictly)."""
    if request.record_key is None:
        return None
    for change in request.preview.get("check") or []:
        if change.get("key_value") is not None:
            return change["key_value"]
    return request.record_key


def reject(db: Session, user_id: int | None, request_id: int, reason: Any) -> dict[str, Any]:
    request = _load(db, user_id, request_id)
    _claim(db, request, "rejected")
    request.status, request.decided_by, request.decided_at = "rejected", user_id, now_utc()
    request.reason = str(reason or "")[:2000]
    _close_task(db, request, "cancelled", user_id, f"Rejected{': ' + request.reason if request.reason else ''}")
    db.commit()
    _audit(db, user_id, request.workspace_id, "action.reject", request=request.id, reason=request.reason or None)
    return request_to_dict(request)


def list_requests(db: Session, user_id: int | None, workspace_id: int, status: str | None) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "apps.actions.approve")
    query = select(ActionRequestRecord).where(ActionRequestRecord.workspace_id == workspace_id)
    if status:
        query = query.where(ActionRequestRecord.status == status)
    return [request_to_dict(r) for r in db.scalars(query.order_by(ActionRequestRecord.id.desc()).limit(200))]


def get_request(db: Session, user_id: int | None, request_id: int) -> dict[str, Any]:
    return request_to_dict(_load(db, user_id, request_id))


__all__ = ["run", "approve", "reject", "list_requests", "get_request", "proposal_for", "Forbidden"]
