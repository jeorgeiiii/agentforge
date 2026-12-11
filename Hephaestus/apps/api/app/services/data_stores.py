"""Stores Hephaestus provisions itself (spec: data stores, slice 2).

PostgreSQL store: a schema plus two login roles inside Hephaestus's OWN Postgres (one database, one backup):
  <ref>_ro  reads the schema   -> the store's encrypted_url (agents, apps, "Try a query")
  <ref>_rw  writes the schema  -> the store's encrypted_write_url (imports, approved "Update records")
Names carry a random part, so a re-created store never reuses an old role. Neither role can read Hephaestus's own
tables or another store: they get USAGE on their schema only, and Postgres grants nothing on tables to PUBLIC.
The passwords exist only inside the encrypted URLs; they never reach the browser or the worker.

DuckDB store: one database file in the deployment's storage (store_ref = its storage key), for files, analytics and
reports. Each use copies it to a private temporary folder and opens it with DuckDB's outside access switched OFF
and the configuration locked, so SQL cannot read the server's files, reach the network, install extensions or
attach other databases. Reads open it read-only; only imports (Task 4) write, and then upload it back.
"""

from __future__ import annotations

import contextlib
import os
import re
import secrets
import shutil
import tempfile
import threading
from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import DataSourceRecord
from .common import ServiceError, now_utc
from .credentials import encrypt_value
from .permissions import require


def _admin_url() -> str:
    url = get_settings().data_stores_admin_url.strip()
    if not url:
        raise ServiceError("PostgreSQL stores are not set up on this server. The Hephaestus admin sets "
                           "DATA_STORES_ADMIN_URL to turn them on; DuckDB stores work without it.", 409)
    return url


def postgres_enabled() -> bool:
    return bool(get_settings().data_stores_admin_url.strip())


def _admin_engine() -> Engine:
    return create_engine(_admin_url(), poolclass=NullPool, connect_args={"connect_timeout": 10})


def _role_url(role: str, password: str) -> str:
    admin = make_url(_admin_url())
    return admin.set(drivername="postgresql", username=role, password=password).render_as_string(hide_password=False)


def _grant_default_privileges(write_url: str, schema: str, read_role: str) -> None:
    """Tables the write role creates later are readable by the read role (run AS the write role, which owns
    them, so the admin needs no membership in it)."""
    engine = create_engine(write_url.replace("postgresql://", "postgresql+psycopg://", 1), poolclass=NullPool)
    try:
        with engine.begin() as conn:
            conn.execute(text(f'ALTER DEFAULT PRIVILEGES IN SCHEMA "{schema}" GRANT SELECT ON TABLES TO "{read_role}"'))
    finally:
        engine.dispose()


def drop_postgres_store(schema: str) -> None:
    """Schema, its tables and both roles go. (Used on failed provisioning and by the retention purge.)"""
    engine = _admin_engine()
    try:
        with engine.begin() as conn:
            # the schema takes its tables and its default privileges with it; then only the database grant
            # ties the roles down (no DROP OWNED: that needs more than a CREATEROLE admin has)
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            database = conn.execute(text("select current_database()")).scalar()
            for role in (f"{schema}_rw", f"{schema}_ro"):
                exists = conn.execute(text("select 1 from pg_roles where rolname = :r"), {"r": role}).scalar()
                if exists:
                    conn.execute(text(f'REVOKE ALL ON DATABASE "{database}" FROM "{role}"'))
                    conn.execute(text(f'DROP ROLE "{role}"'))
    finally:
        engine.dispose()


def provision_postgres(db: Session, user_id: int | None, workspace_id: int, *, name: str,
                       description: str = "") -> DataSourceRecord:
    require(db, user_id, workspace_id, "build.data.manage")
    name = (name or "").strip()[:200]
    if not name:
        raise ServiceError("Give the store a name, e.g. 'Front desk data'.", 422)
    timeout_ms = get_settings().data_source_query_timeout_seconds * 1000
    schema = f"hs_{secrets.token_hex(6)}"  # generated: safe to put in DDL
    read_role, write_role = f"{schema}_ro", f"{schema}_rw"
    read_pw, write_pw = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    engine = _admin_engine()
    try:
        with engine.begin() as conn:  # roles and schema in one transaction: all or nothing
            database = conn.execute(text("select current_database()")).scalar()
            for role, password in ((read_role, read_pw), (write_role, write_pw)):
                conn.execute(text(f"CREATE ROLE \"{role}\" LOGIN PASSWORD '{password}' NOINHERIT NOCREATEDB "
                                  f"NOCREATEROLE CONNECTION LIMIT 5"))
                conn.execute(text(f'ALTER ROLE "{role}" SET search_path = "{schema}"'))
                conn.execute(text(f'ALTER ROLE "{role}" SET statement_timeout = {int(timeout_ms)}'))
            conn.execute(text(f'ALTER ROLE "{read_role}" SET default_transaction_read_only = on'))
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            conn.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{read_role}"'))
            conn.execute(text(f'GRANT USAGE, CREATE ON SCHEMA "{schema}" TO "{write_role}"'))
            conn.execute(text(f'GRANT CONNECT ON DATABASE "{database}" TO "{read_role}", "{write_role}"'))
    finally:
        engine.dispose()
    try:
        _grant_default_privileges(_role_url(write_role, write_pw), schema, read_role)
        record = DataSourceRecord(workspace_id=workspace_id, name=name, kind="postgres", mode="provisioned",
                                  store_ref=schema, description=(description or "").strip()[:4000],
                                  encrypted_url=encrypt_value(_role_url(read_role, read_pw)),
                                  encrypted_write_url=encrypt_value(_role_url(write_role, write_pw)),
                                  max_rows=min(200, get_settings().data_source_max_rows),
                                  schema_cache={"tables": [], "truncated": False}, last_tested_at=now_utc(),
                                  created_by=user_id)
        db.add(record)
        db.commit()
    except Exception:
        db.rollback()
        drop_postgres_store(schema)
        raise
    db.refresh(record)
    return record


def store_label(record: DataSourceRecord) -> str:
    return {"postgres": "Hephaestus store · PostgreSQL", "duckdb": "Hephaestus store · DuckDB"}.get(record.kind,
                                                                                                  "Hephaestus store")


def capabilities() -> dict[str, Any]:
    return {"postgres": postgres_enabled(), "duckdb": True}


# ------------------------------------------------------------------ DuckDB

DUCKDB_CONNECT = {"threads": 2, "memory_limit": "1GB", "autoinstall_known_extensions": False,
                  "autoload_known_extensions": False}


def _sql_text(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def lock_duckdb(conn: Any, allowed_dirs: list[str] | None = None) -> None:
    """Run right after connecting, before any other SQL, in this order (DuckDB refuses another order):
    the private folder of an import Hephaestus itself runs (its staging database), then outside access OFF (no files, URLs,
    ATTACH elsewhere, INSTALL, COPY ... TO), then the configuration locked so no query can undo it."""
    if allowed_dirs:
        conn.execute(f"SET allowed_directories = [{', '.join(_sql_text(d) for d in allowed_dirs)}]")
    conn.execute("SET enable_external_access = false")
    conn.execute("SET lock_configuration = true")


def provision_duckdb(db: Session, user_id: int | None, workspace_id: int, *, name: str,
                     description: str = "") -> DataSourceRecord:
    import duckdb

    from .storage import get_storage

    require(db, user_id, workspace_id, "build.data.manage")
    name = (name or "").strip()[:200]
    if not name:
        raise ServiceError("Give the store a name, e.g. 'Monthly reports'.", 422)
    key = f"ws-{workspace_id}/stores/hs_{secrets.token_hex(6)}.duckdb"
    folder = tempfile.mkdtemp(prefix="hs-duck-")
    try:
        path = os.path.join(folder, "store.duckdb")
        duckdb.connect(path).close()  # an empty database file
        with open(path, "rb") as handle:
            get_storage().put(key, handle.read(), "application/octet-stream")
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    record = DataSourceRecord(workspace_id=workspace_id, name=name, kind="duckdb", mode="provisioned", store_ref=key,
                              description=(description or "").strip()[:4000],
                              encrypted_url=encrypt_value(f"duckdb:///{key}"),
                              max_rows=min(200, get_settings().data_source_max_rows),
                              schema_cache={"tables": [], "truncated": False}, last_tested_at=now_utc(),
                              created_by=user_id)
    db.add(record)
    try:
        db.commit()
    except Exception:
        db.rollback()
        get_storage().delete(key)
        raise
    db.refresh(record)
    return record


@contextlib.contextmanager
def open_duckdb(record: DataSourceRecord, *, write: bool, allowed_dirs: list[str] | None = None) -> Iterator[Any]:
    """A private copy of the store's file; a write context uploads the file back only if the block succeeded."""
    import duckdb

    from .storage import get_storage

    if record.kind != "duckdb" or not record.store_ref:
        raise ServiceError("This is not a DuckDB store.", 422)
    storage = get_storage()
    folder = tempfile.mkdtemp(prefix="hs-duck-")
    path = os.path.join(folder, "store.duckdb")
    try:
        with open(path, "wb") as handle:
            for part in storage.get(record.store_ref):
                handle.write(part)
        conn = duckdb.connect(path, read_only=not write, config=DUCKDB_CONNECT)
        try:
            lock_duckdb(conn, allowed_dirs)
            yield conn
            if write:
                conn.execute("CHECKPOINT")
        finally:
            conn.close()
        if write:
            with open(path, "rb") as handle:
                storage.put(record.store_ref, handle.read(), "application/octet-stream")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


_QUOTED_OR_PARAM = re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|::|(?<![:\w]):([A-Za-z_]\w*)")


def duckdb_params(sql: str) -> str:
    """Hephaestus writes values as :name (as in PostgreSQL through SQLAlchemy); DuckDB spells them $name.
    Text in quotes and :: casts are left alone."""
    return _QUOTED_OR_PARAM.sub(lambda m: f"${m.group(1)}" if m.group(1) else m.group(0), sql)


def duckdb_select(record: DataSourceRecord, sql: str, params: dict[str, Any] | None, max_rows: int) -> dict[str, Any]:
    from .data_sources import _cell

    timeout = get_settings().data_source_query_timeout_seconds
    with open_duckdb(record, write=False) as conn:
        timer = threading.Timer(timeout, conn.interrupt)  # DuckDB has no statement timeout of its own
        timer.start()
        try:
            cursor = conn.execute(duckdb_params(sql) if params else sql, params or None)
            columns = [d[0] for d in cursor.description or []]
            rows = cursor.fetchmany(max_rows + 1)
        finally:
            timer.cancel()
    truncated = len(rows) > max_rows
    records = [{col: _cell(value) for col, value in zip(columns, row)} for row in rows[:max_rows]]
    return {"columns": columns, "rows": records, "row_count": len(records), "truncated": truncated}


def duckdb_schema(record: DataSourceRecord) -> dict[str, Any]:
    from .data_sources import MAX_TABLES

    with open_duckdb(record, write=False) as conn:
        rows = conn.execute("select table_name, column_name, data_type from information_schema.columns "
                            "where table_schema = 'main' order by table_name, ordinal_position").fetchall()
    tables: dict[str, list[dict[str, str]]] = {}
    for table, column, kind in rows:
        tables.setdefault(table, []).append({"name": column, "type": kind})
    listed = [{"name": name, "columns": cols} for name, cols in sorted(tables.items())][:MAX_TABLES]
    return {"tables": listed, "truncated": len(tables) > MAX_TABLES}


# ------------------------------------------------------------------ create, delete, purge

KINDS = ("postgres", "duckdb")


def create_store(db: Session, user_id: int | None, workspace_id: int, *, kind: str, name: str,
                 description: str = "") -> DataSourceRecord:
    if kind not in KINDS:
        raise ServiceError("Choose PostgreSQL (app data, records) or DuckDB (files, analytics, reports).", 422)
    maker = provision_postgres if kind == "postgres" else provision_duckdb
    return maker(db, user_id, workspace_id, name=name, description=description)


def _set_login(schema: str, allowed: bool) -> None:
    engine = _admin_engine()
    try:
        with engine.begin() as conn:
            for role in (f"{schema}_ro", f"{schema}_rw"):
                if conn.execute(text("select 1 from pg_roles where rolname = :r"), {"r": role}).scalar():
                    conn.execute(text(f'ALTER ROLE "{role}" {"LOGIN" if allowed else "NOLOGIN"}'))
    finally:
        engine.dispose()


def delete_store(db: Session, user_id: int | None, record: DataSourceRecord, confirm_name: Any) -> DataSourceRecord:
    """Stops the store at once (its logins switched off); the data stays until the restore window passes and
    the retention job purges it. The person types the store's name to confirm."""
    require(db, user_id, record.workspace_id, "build.data.manage")
    if str(confirm_name or "").strip() != record.name.strip():
        raise ServiceError(f"Type the store's name ('{record.name}') to delete it.", 422)
    if record.kind == "postgres":
        _set_login(record.store_ref, False)
    record.deleted_at = now_utc()
    db.commit()
    return record


def purge_store(db: Session, record: DataSourceRecord) -> None:
    """Removes a provisioned store's data for good: the schema and roles, or the DuckDB file."""
    from .storage import get_storage

    if record.mode == "provisioned" and record.store_ref:
        if record.kind == "postgres":
            drop_postgres_store(record.store_ref)
        elif record.kind == "duckdb":
            get_storage().delete(record.store_ref)
    db.delete(record)
