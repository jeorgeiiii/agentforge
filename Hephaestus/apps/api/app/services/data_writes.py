"""#10 Update records - changing a company's own database, safely. Works the same for any database and industry.

Off unless an owner turns it on, in three places:
  1. a SEPARATE write login for the database (the read-only login stays as it is);
  2. the data dictionary's "writable" list - exactly which tables and columns may change:
        "writable": {"orders": {"key": "id", "update": ["status", "notes"], "insert": ["customer_id", "status"]}}
     ("approval": false on a table lets workflows change it without a person approving - owners only, default true);
  3. the 'Update records' block in a workflow.

How a change happens:
  preview  -> current value vs new value per record (nothing changes) - shown to the approver
  apply    -> only after a person approved in this run; re-reads the records and refuses if they changed since
              the preview; one database transaction (all rows or none); updates by key must hit exactly one row.
Only INSERT and UPDATE by key - never DELETE, never free SQL; table/column names must be real ones from the schema.
Every change is kept in record_changes (before -> after; masked columns stay masked) and the audit log; the
idempotency key (run + block + record) means a retried step never writes twice.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import Session

from agentforge_core.masking import mask_value

from ..config import get_settings
from ..models import AuditEventRecord, DataSourceRecord, GraphRecord, RecordChangeRecord, RunRecord
from .common import Forbidden, ServiceError, now_utc
from .credentials import decrypt_value, encrypt_value

MAX_ROWS_PER_CALL = 200
OPERATIONS = ("update", "insert")


# --------------------------------------------------------------------------------------------- settings

def _tables(schema_cache: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """lower-case table name (without 'public.') -> {"name": real name, "columns": {lower: real}}."""
    out = {}
    for table in (schema_cache or {}).get("tables") or []:
        out[table["name"].lower().removeprefix("public.")] = {
            "name": table["name"], "columns": {c["name"].lower(): c["name"] for c in table["columns"]}}
    return out


def validate_writable(raw: Any, schema_cache: dict[str, Any] | None) -> dict[str, Any]:
    """The dictionary's "writable" part. Mistakes are errors (not warnings): write permissions must be exact."""
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise ServiceError('writable must look like {"orders": {"key": "id", "update": ["status"]}}.', 422)
    tables = _tables(schema_cache)
    if not tables:
        raise ServiceError("Test the connection first, so Hephaestus knows the real tables and columns.", 422)
    cleaned = {}
    for table, rule in raw.items():
        found = tables.get(str(table).lower().removeprefix("public."))
        if found is None:
            raise ServiceError(f"writable: there is no table '{table}'.", 422)
        if not isinstance(rule, dict) or not rule.get("key"):
            raise ServiceError(f"writable '{table}': say which column identifies a record (\"key\").", 422)
        columns = found["columns"]

        def real(name: Any, where: str) -> str:
            column = columns.get(str(name).lower())
            if column is None:
                raise ServiceError(f"writable '{table}': {where} column '{name}' does not exist.", 422)
            return column

        key = real(rule["key"], "key")
        update = [real(c, "update") for c in rule.get("update") or []]
        insert = [real(c, "insert") for c in rule.get("insert") or []]
        if key in update:
            raise ServiceError(f"writable '{table}': the key column '{key}' can't be changed.", 422)
        if not update and not insert:
            raise ServiceError(f"writable '{table}': list the columns that may be changed (update) or filled (insert).", 422)
        if "approval" in rule and not isinstance(rule["approval"], bool):
            raise ServiceError(f"writable '{table}': approval must be true or false.", 422)
        cleaned[found["name"]] = {"key": key, "update": update, "insert": insert,
                                  "approval": rule.get("approval", True)}
    return cleaned


def set_write_url(record: DataSourceRecord, url: str | None) -> None:
    """The write login must point at the SAME database as the read login (only the user may differ)."""
    from .data_sources import _check_host, _parse

    if not url:
        record.encrypted_write_url = None
        return
    from .data_sources import connected_engine, ssh_of

    kind, parsed = _parse(str(url))
    route = ssh_of(record)
    _check_host(kind, parsed, route)
    read_kind, read = _parse(decrypt_value(record.encrypted_url))
    if (kind, parsed.host, parsed.port, parsed.database) != (read_kind, read.host, read.port, read.database):
        raise ServiceError("The write login must be for the same database as the read login (only the user differs).", 422)
    try:
        with connected_engine(kind, parsed, route, factory=_write_engine) as engine, engine.connect():
            pass
    except (SQLAlchemyError, DBAPIError, OSError) as error:
        from .data_sources import _friendly_error

        raise ServiceError(f"Could not connect with the write login: {_friendly_error(error)}", 422) from error
    record.encrypted_write_url = encrypt_value(str(url).strip())


def _write_engine(kind: str, url: URL) -> Engine:
    timeout = get_settings().data_source_query_timeout_seconds
    if url.host == "localhost":
        url = url.set(host="127.0.0.1")
    if kind == "postgres":
        return create_engine(url, poolclass=NullPool, connect_args={
            "connect_timeout": 10, "options": f"-c statement_timeout={timeout * 1000}"})
    if kind == "mysql":
        return create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 10, "read_timeout": timeout})
    return create_engine(f"sqlite:///{(url.database or '').replace(chr(92), '/')}", poolclass=NullPool)


# --------------------------------------------------------------------------------------------- planning

def _same(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is None and b is None
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return str(a) == str(b)


def _rule(record: DataSourceRecord, table: str) -> tuple[str, dict[str, Any]]:
    writable = (record.dictionary or {}).get("writable") or {}
    for name, rule in writable.items():
        if name.lower().removeprefix("public.") == str(table).lower().removeprefix("public."):
            return name, rule
    allowed = ", ".join(writable) or "none yet"
    raise ServiceError(f"'{table}' is not writable. Writable tables (data dictionary): {allowed}.", 422)


def _dq(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _current_values(record: DataSourceRecord, table: str, key: str, columns: list[str],
                    keys: list[Any]) -> dict[str, dict[str, Any]]:
    """Today's values of the records about to change (for the preview and the 'changed since?' check)."""
    from .data_sources import _cell, _engine, _friendly_error, _parse

    current: dict[str, dict[str, Any]] = {}
    if record.kind == "duckdb":  # a Hephaestus DuckDB store: its file, opened read-only and locked
        from .data_stores import open_duckdb

        names = ", ".join(_dq(c) for c in [key, *columns])
        with open_duckdb(record, write=False) as conn:
            cursor = conn.execute(f"SELECT {names} FROM {_dq(table)} WHERE {_dq(key)} IN "
                                  f"({', '.join('?' for _ in keys)})", list(keys))
            heads = [d[0] for d in cursor.description]
            for found in cursor.fetchall():
                row = dict(zip(heads, found))
                current[str(row[key])] = {c: _cell(row[c]) for c in columns}
        return current
    from .data_sources import connected_engine, ssh_of

    kind, parsed = _parse(decrypt_value(record.encrypted_url))
    marks = ", ".join(f":k{i}" for i in range(len(keys)))
    try:
        with connected_engine(kind, parsed, ssh_of(record)) as engine, engine.connect() as connection:
            quote = engine.dialect.identifier_preparer.quote
            names = ", ".join(quote(c) for c in [key, *columns])
            result = connection.execute(text(f"SELECT {names} FROM {quote(table)} WHERE {quote(key)} IN ({marks})"),
                                        {f"k{i}": k for i, k in enumerate(keys)})
            for found in result.mappings():
                current[str(found[key])] = {c: _cell(found[c]) for c in columns}
            connection.rollback()
    except (SQLAlchemyError, DBAPIError, OSError) as error:
        raise ServiceError(f"The database said: {_friendly_error(error)}", 422) from error
    return current


def plan(record: DataSourceRecord, operation: str, table: str, rows: Any) -> dict[str, Any]:
    """Current vs new values per record; nothing is changed. Problems (unknown column, record not found ...) are
    listed - apply refuses while there are any."""
    if operation not in OPERATIONS:
        raise ServiceError(f"operation must be {' or '.join(OPERATIONS)} (records are never deleted).", 422)
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ServiceError("rows must be a list of records, e.g. [{\"id\": 7, \"status\": \"confirmed\"}].", 422)
    if len(rows) > MAX_ROWS_PER_CALL:
        raise ServiceError(f"{len(rows)} records at once is too many (limit {MAX_ROWS_PER_CALL}).", 422)
    table, rule = _rule(record, table)
    key, allowed = rule["key"], rule[operation]
    lookup = {c.lower(): c for c in allowed + [key]}
    problems, changes, unchanged = [], [], 0
    cleaned_rows = []
    for number, row in enumerate(rows, 1):
        values = {}
        for name, value in row.items():
            column = lookup.get(str(name).lower())
            if column is None or (column == key and operation == "insert" and key not in allowed):
                problems.append(f"record {number}: '{name}' can't be {'set' if operation == 'insert' else 'changed'} "
                                f"(allowed: {', '.join(allowed)})")
                continue
            values[column] = value
        if operation == "update" and values.get(key) in (None, ""):
            problems.append(f"record {number}: the key '{key}' is missing")
        cleaned_rows.append(values)
    current: dict[str, dict[str, Any]] = {}
    if operation == "update" and not problems:
        keys = [r[key] for r in cleaned_rows]
        if len({str(k) for k in keys}) != len(keys):
            problems.append(f"the same '{key}' appears twice - one change per record")
        current = _current_values(record, table, key, rule["update"], keys)
    for number, values in enumerate(cleaned_rows, 1):
        if operation == "insert":
            changes.append({"operation": "insert", "record_key": str(values.get(key, "")), "before": None,
                            "after": values, "changed": sorted(values)})
            continue
        record_key = str(values.get(key))
        if record_key not in current:
            if not any(p.startswith(f"record {number}:") for p in problems):
                problems.append(f"record {number}: no record with {key} = {record_key}")
            continue
        before = current[record_key]
        changed = sorted(c for c, v in values.items() if c != key and not _same(before.get(c), v))
        if not changed:
            unchanged += 1
            continue
        changes.append({"operation": "update", "record_key": record_key, "key_value": values[key],
                        "before": {c: before.get(c) for c in changed}, "after": {c: values[c] for c in changed},
                        "changed": changed})
    text_ = (f"{len(changes)} record(s) to {operation} in {table}" + (f", {unchanged} already up to date" if unchanged else "")
             + (f" - {len(problems)} problem(s)" if problems else ""))
    return {"table": table, "key": key, "operation": operation, "changes": changes, "unchanged": unchanged,
            "problems": problems, "approval_required": rule["approval"], "text": text_}


# --------------------------------------------------------------------------------------------- applying

def _approval(db: Session, run: RunRecord) -> AuditEventRecord | None:
    """The latest human approval recorded in this run (Human Approval block)."""
    return db.scalars(select(AuditEventRecord).where(
        AuditEventRecord.action == "run.approve", AuditEventRecord.resource_type == "run",
        AuditEventRecord.resource_id == str(run.id), AuditEventRecord.outcome == "success",
    ).order_by(AuditEventRecord.id.desc())).first()


def _masked(record: DataSourceRecord, values: dict[str, Any] | None) -> dict[str, Any] | None:
    masking = (record.dictionary or {}).get("masking") or {}
    if values is None or not masking:
        return values
    return {c: (mask_value(v, masking[c.lower()]) if c.lower() in masking else v) for c, v in values.items()}


def _run_for(db: Session, record: DataSourceRecord, workflow_id: str) -> tuple[RunRecord, GraphRecord]:
    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None:
        raise Forbidden("The run is unknown, so it can't change company data.")
    if graph.workspace_id != record.workspace_id:
        raise Forbidden("This database belongs to another workspace.")
    return run, graph


def apply(db: Session, record: DataSourceRecord, workflow_id: str, block_id: str, operation: str, table: str,
          rows: Any, expected: Any = None) -> dict[str, Any]:
    run, _ = _run_for(db, record, workflow_id)
    if not record.encrypted_write_url and record.kind != "duckdb":  # a DuckDB store is written through its file
        raise ServiceError(f"Changes are off for '{record.name}': an owner must add a write login on the Company "
                           "data page first.", 422)
    proposal = plan(record, operation, table, rows)
    if proposal["problems"]:
        raise ServiceError("Nothing was changed: " + "; ".join(proposal["problems"][:10]), 422)
    approval = _approval(db, run)
    if proposal["approval_required"] and approval is None:
        raise ServiceError(f"Nothing was changed: changes to '{proposal['table']}' need a person's approval first - "
                           "put a Human Approval block before this one.", 422)
    check_expected(proposal, expected)
    return write_changes(db, record, proposal, idempotency_prefix=f"{workflow_id}:{block_id}",
                         approved_by=approval.actor_user_id if approval else None, run_id=run.id)


def check_expected(proposal: dict[str, Any], expected: Any) -> None:
    """The approver saw a preview: the records must still look like it (else nothing is written)."""
    if expected is None:
        return
    seen = {c["record_key"]: c for c in (expected.get("changes") if isinstance(expected, dict) else expected) or []
            if isinstance(c, dict)}
    for change in proposal["changes"]:
        before = (seen.get(change["record_key"]) or {}).get("before") or {}
        moved = [c for c in change["changed"] if c in before and not _same(before[c], change["before"][c])]
        if change["operation"] == "update" and (change["record_key"] not in seen or moved):
            raise ServiceError(f"Nothing was changed: record {change['record_key']} is different from the approved "
                               f"preview ({', '.join(moved) or 'not in the preview'}) - it changed since; preview "
                               "and approve again.", 409)


def write_changes(db: Session, record: DataSourceRecord, proposal: dict[str, Any], *, idempotency_prefix: str,
                  approved_by: int | None, run_id: int | None = None) -> dict[str, Any]:
    """Writes a checked proposal (see plan): history entries first ('pending'), then one transaction on the
    database (every record or none), then 'applied'. Callers check permission and approval before this."""
    from .data_sources import _friendly_error

    operation = proposal["operation"]
    table, key = proposal["table"], proposal["key"]
    todo, skipped = [], 0
    for index, change in enumerate(proposal["changes"]):
        idem = f"{idempotency_prefix}:{table}:{change['record_key'] if operation == 'update' else index}"[:300]
        existing = db.scalars(select(RecordChangeRecord).where(RecordChangeRecord.idempotency_key == idem)).first()
        if existing is not None and existing.status == "applied":
            skipped += 1
            continue
        if existing is not None and existing.status == "pending":
            raise ServiceError(f"An earlier attempt to change record {change['record_key']} in {table} was interrupted; "
                               "check that record by hand, then run again.", 409)
        entry = existing or RecordChangeRecord(workspace_id=record.workspace_id, data_source_id=record.id,
                                               run_id=run_id, idempotency_key=idem, table_name=table,
                                               operation=operation, record_key=change["record_key"])
        entry.status, entry.error, entry.approved_by = "pending", None, approved_by
        entry.before, entry.after = _masked(record, change["before"]), _masked(record, change["after"])
        db.add(entry)
        todo.append((change, entry))
    db.commit()  # 'pending' is saved BEFORE touching the database (see the docstring)
    try:
        if record.kind == "duckdb":
            _write_duckdb(record, operation, table, key, todo)
        else:
            _write_sql(record, operation, table, key, todo)
    except ServiceError as error:
        _mark(db, todo, "failed", error.message)
        raise
    except (SQLAlchemyError, DBAPIError, OSError) as error:
        message = _friendly_error(error)
        _mark(db, todo, "failed", message)
        raise ServiceError(f"Nothing was changed - the database said: {message}", 422) from error
    except Exception as error:  # duckdb.Error and the like
        message = (str(error).strip().splitlines() or [type(error).__name__])[0][:300]
        _mark(db, todo, "failed", message)
        raise ServiceError(f"Nothing was changed - the database said: {message}", 422) from error
    _mark(db, todo, "applied", None)
    done = len(todo)
    if done:  # the graph copy follows the data (no-op when graph search is off)
        from . import graph_sync

        graph_sync.safe_schedule(record.workspace_id)
    return {"table": table, "operation": operation, "applied": done, "already_applied": skipped,
            "unchanged": proposal["unchanged"], "record_keys": [e.record_key for _, e in todo],
            "approved_by": approved_by,
            "text": f"{done} record(s) {operation}d in {table}" + (f", {skipped} were already done" if skipped else "")}


def _write_sql(record: DataSourceRecord, operation: str, table: str, key: str, todo: list) -> None:
    from .data_sources import _parse, connected_engine, ssh_of

    if not record.encrypted_write_url:
        raise ServiceError(f"Changes are off for '{record.name}': an owner must add a write login on the Company "
                           "data page first.", 422)
    kind, parsed = _parse(decrypt_value(record.encrypted_write_url))
    with connected_engine(kind, parsed, ssh_of(record), factory=_write_engine) as engine, \
            engine.begin() as connection:  # one transaction: every record or none
        quote = engine.dialect.identifier_preparer.quote
        for change, entry in todo:
            values = change["after"]
            if operation == "update":
                sets = ", ".join(f"{quote(c)} = :v{i}" for i, c in enumerate(values))
                params = {f"v{i}": v for i, v in enumerate(values.values())} | {"key": change["key_value"]}
                result = connection.execute(text(f"UPDATE {quote(table)} SET {sets} WHERE {quote(key)} = :key"), params)
                if result.rowcount != 1:
                    raise ServiceError(f"record {change['record_key']}: {result.rowcount} rows matched instead of 1 "
                                       "- nothing was changed.", 409)
            else:
                columns = list(values)
                sql = (f"INSERT INTO {quote(table)} ({', '.join(quote(c) for c in columns)}) "
                       f"VALUES ({', '.join(f':v{i}' for i in range(len(columns)))})")
                result = connection.execute(text(sql), {f"v{i}": values[c] for i, c in enumerate(columns)})
                if result.lastrowid is not None and not entry.record_key:
                    entry.record_key = str(result.lastrowid)


def _write_duckdb(record: DataSourceRecord, operation: str, table: str, key: str, todo: list) -> None:
    """A Hephaestus DuckDB store: one transaction on its file; the file is uploaded back only if it commits."""
    from .data_stores import open_duckdb

    with open_duckdb(record, write=True) as conn:
        conn.execute("BEGIN")
        try:
            for change, _ in todo:
                values = change["after"]
                if operation == "update":
                    sets = ", ".join(f"{_dq(c)} = ?" for c in values)
                    count = conn.execute(f"UPDATE {_dq(table)} SET {sets} WHERE {_dq(key)} = ?",
                                         [*values.values(), change["key_value"]]).fetchone()[0]
                    if count != 1:
                        raise ServiceError(f"record {change['record_key']}: {count} rows matched instead of 1 "
                                           "- nothing was changed.", 409)
                else:
                    columns = list(values)
                    conn.execute(f"INSERT INTO {_dq(table)} ({', '.join(_dq(c) for c in columns)}) "
                                 f"VALUES ({', '.join('?' for _ in columns)})", [values[c] for c in columns])
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise


def _mark(db: Session, todo: list, status: str, error: str | None) -> None:
    for _, entry in todo:
        entry.status, entry.error = status, error
        if status == "applied":
            entry.applied_at = now_utc()
    db.commit()


def change_to_dict(change: RecordChangeRecord) -> dict[str, Any]:
    def iso(value: dt.datetime | None):
        return value.isoformat() if value else None
    return {"id": change.id, "table": change.table_name, "operation": change.operation, "record_key": change.record_key,
            "status": change.status, "before": change.before, "after": change.after, "approved_by": change.approved_by,
            "run_id": change.run_id, "error": change.error, "created_at": iso(change.created_at),
            "applied_at": iso(change.applied_at)}
