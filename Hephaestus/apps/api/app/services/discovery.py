"""Schema discovery (step 3a): read a company database's real structure with code only - no AI.

Uses the same read-only connection as every other read (data_sources._engine: read-only transaction, statement
timeout). Per table/view: columns and types, a capped row count, the key (primary-key constraint, else the first
candidate from agentforge_core.discovery.key_candidates that is unique and never empty in a capped sample), foreign
keys, and suggested masks. Links between tables come from foreign keys or same-named keys. The report feeds the
Ontology proposal (services/ontology_proposal.py); nothing is saved or published here.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.orm import Session

from agentforge_core.discovery import composite_key_sql, infer_links, key_candidates, suggest_mask

from .common import ServiceError
from .credentials import decrypt_value
from .data_sources import (MAX_TABLES, SYSTEM_SCHEMAS, _check_host, _friendly_error, _parse, connected_engine,
                           get_source, ssh_of)

ROW_CAP = 100_000       # counts stop here ("100000+")
SAMPLE = 10_000         # key uniqueness is checked on at most this many rows
MAX_KEY_TRIES = 4


def _quoted(connection, schema: str | None, name: str) -> str:
    quote = connection.dialect.identifier_preparer.quote
    return f"{quote(schema)}.{quote(name)}" if schema else quote(name)


def _count(connection, table_sql: str) -> int:
    return int(connection.execute(text(f"SELECT count(*) FROM (SELECT 1 FROM {table_sql} LIMIT {ROW_CAP + 1}) AS s")).scalar() or 0)


def _is_unique(connection, table_sql: str, column_sql: str) -> bool:
    row = connection.execute(text(
        f"SELECT count(*) AS n, count(DISTINCT c) AS d, count(c) AS filled "
        f"FROM (SELECT {column_sql} AS c FROM {table_sql} LIMIT {SAMPLE}) AS s")).one()
    return row.n > 0 and row.n == row.d == row.filled


MAX_KEY_COLUMNS = 4   # a combined key of more columns than this is not proposed


def _combined_key(connection, kind: str, table_sql: str, entry: dict[str, Any], pk: list[str]) -> None:
    """A table without a single key column may still be identified by columns TOGETHER:
    its declared composite primary key, or else its link columns (foreign keys) if they are unique together in a
    sample - the usual shape of tables that join two others (attendance, hero_power, ...). Sets key_columns."""
    if 2 <= len(pk) <= MAX_KEY_COLUMNS:
        entry["key_columns"], entry["key_evidence"] = list(pk), f"primary key of {len(pk)} columns"
        return
    if pk or not entry.get("rows"):
        return
    links = list(dict.fromkeys(fk["column"] for fk in entry["foreign_keys"]))
    if 2 <= len(links) <= MAX_KEY_COLUMNS and _is_unique(connection, table_sql, composite_key_sql(kind, links)):
        entry["key_columns"], entry["key_evidence"] = links, "link columns unique together in sample"


def discover(db: Session, user_id: int | None, source_id: int) -> dict[str, Any]:
    record = get_source(db, user_id, source_id, "editor")
    if record.kind not in ("postgres", "mysql", "sqlite"):
        raise ServiceError("Discovery works on connected PostgreSQL, MySQL and SQLite databases.", 422)
    kind, url = _parse(decrypt_value(record.encrypted_url))
    route = ssh_of(record)
    _check_host(kind, url, route)
    masked = {k.lower(): v for k, v in ((record.dictionary or {}).get("masking") or {}).items()}
    tables: list[dict[str, Any]] = []
    warnings: list[str] = []
    try:
        with connected_engine(kind, url, route) as engine, engine.connect() as connection:
            inspector = inspect(connection)
            schemas = [None] if kind == "sqlite" else [
                s for s in inspector.get_schema_names() if s not in SYSTEM_SCHEMAS and not s.startswith("pg_")]
            if kind == "postgres":   # only schemas this login may use (raw tables behind masking views stay out)
                schemas = [s for s in schemas if connection.execute(
                    text("SELECT has_schema_privilege(:s, 'USAGE')"), {"s": s}).scalar()]
            for schema in schemas:
                views = set(inspector.get_view_names(schema=schema))
                for name in sorted(inspector.get_table_names(schema=schema) + list(views)):
                    if len(tables) >= MAX_TABLES:
                        warnings.append(f"Stopped after {MAX_TABLES} tables.")
                        break
                    full = name if schema in (None, "public") else f"{schema}.{name}"
                    table_sql = _quoted(connection, None if schema in (None, "public") and kind != "mysql" else schema, name)
                    columns = [{"name": c["name"], "type": str(c["type"]), "nullable": bool(c.get("nullable", True))}
                               for c in inspector.get_columns(name, schema=schema)]
                    entry: dict[str, Any] = {"name": full, "kind": "view" if name in views else "table",
                                             "columns": columns, "key": None, "key_evidence": None,
                                             "foreign_keys": [], "sensitive": {}}
                    try:
                        rows = _count(connection, table_sql)
                        entry["rows"], entry["rows_capped"] = min(rows, ROW_CAP), rows > ROW_CAP
                        if name not in views:
                            pk = inspector.get_pk_constraint(name, schema=schema).get("constrained_columns") or []
                            if len(pk) == 1:
                                entry["key"], entry["key_evidence"] = pk[0], "primary key"
                            for fk in inspector.get_foreign_keys(name, schema=schema):
                                if len(fk.get("constrained_columns") or []) == 1 and fk.get("referred_table"):
                                    target = fk["referred_table"]
                                    if fk.get("referred_schema") not in (None, "public"):
                                        target = f"{fk['referred_schema']}.{target}"
                                    entry["foreign_keys"].append({"column": fk["constrained_columns"][0],
                                                                  "to_table": target,
                                                                  "to_column": (fk.get("referred_columns") or [""])[0]})
                        if entry["key"] is None and entry["rows"]:
                            for candidate in key_candidates(full, [c["name"] for c in columns])[:MAX_KEY_TRIES]:
                                if _is_unique(connection, table_sql, connection.dialect.identifier_preparer.quote(candidate)):
                                    entry["key"], entry["key_evidence"] = candidate, "unique in sample"
                                    break
                        if entry["key"] is None and name not in views:
                            _combined_key(connection, kind, table_sql, entry, pk)
                    except (SQLAlchemyError, DBAPIError) as error:
                        connection.rollback()
                        warnings.append(f"{full}: could not read details ({_friendly_error(error)[:120]}).")
                    for column in columns:
                        mask = masked.get(column["name"].lower()) or suggest_mask(column["name"])
                        if mask:
                            entry["sensitive"][column["name"]] = mask
                    tables.append(entry)
            connection.rollback()   # never keep anything
    except (SQLAlchemyError, DBAPIError, OSError) as error:
        raise ServiceError(f"Could not read the database: {_friendly_error(error)}", 422) from error
    links, link_warnings = infer_links(tables)
    return {"data_source_id": record.id, "name": record.name, "tables": tables, "links": links,
            "warnings": warnings + link_warnings}
