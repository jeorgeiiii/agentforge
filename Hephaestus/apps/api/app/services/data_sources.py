"""Company databases ("data sources") - connected READ-ONLY so agents and workflows can look things up.

How a company uses it:
  1. An owner adds the database address (best: a database user that can only read). Hephaestus tests it,
     reads the list of tables/columns and stores the address encrypted with the vault key.
  2. Workflows use the "Company database" block; AI agents get it as a tool and write their own SELECTs.
  3. Every query runs HERE in the API (the worker never sees the address), after checking that the
     workflow belongs to the same workspace as the database.

Safety layers (any one of them stops a write):
  - only one statement, and it must start with SELECT / WITH / SHOW / VALUES / TABLE / DESCRIBE;
  - the connection itself is read-only (PostgreSQL default_transaction_read_only, MySQL READ ONLY
    transaction, SQLite mode=ro) - so even a sneaky "WITH ... DELETE" fails;
  - a time limit per query and a maximum number of rows returned;
  - private/local addresses are refused in production unless DATA_SOURCES_ALLOW_PRIVATE=true.
Recommend companies still create a read-only database user for Hephaestus (defence in depth).
"""

from __future__ import annotations

import datetime as dt
import decimal
import ipaddress
import re
import socket
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.exc import ArgumentError, DBAPIError, NoSuchModuleError, SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from agentforge_core.business_concepts import CONCEPTS
from agentforge_core.masking import evasion_problem, mask_rows, validate_masking
from agentforge_core.timezones import DEFAULT_TIMEZONE, is_timezone, today_in

from ..config import get_settings
from ..models import DataSourceRecord, GraphRecord, RunRecord

from .permissions import require
from .common import Forbidden, NotFound, ServiceError, now_utc
from .credentials import decrypt_value, encrypt_value

KINDS = {"postgres": "postgresql+psycopg", "mysql": "mysql+pymysql", "sqlite": "sqlite"}
_SCHEMES = {"postgres": "postgres", "postgresql": "postgres", "postgresql+psycopg": "postgres",
            "mysql": "mysql", "mysql+pymysql": "mysql", "sqlite": "sqlite"}
SYSTEM_SCHEMAS = {"information_schema", "pg_catalog", "pg_toast", "mysql", "performance_schema", "sys"}
ALLOWED_FIRST_WORDS = {"select", "with", "show", "values", "table", "describe", "desc"}
MAX_TABLES = 300
MAX_CELL_CHARS = 2000


# ------------------------------------------------------------------ addresses


def _parse(url: str) -> tuple[str, URL]:
    """'postgresql://user:pass@host/db' -> ('postgres', SQLAlchemy URL with our driver)."""
    try:
        parsed = make_url(url.strip())
    except ArgumentError as error:
        raise ServiceError("That doesn't look like a database address. Example: "
                           "postgresql://readonly_user:password@db.company.com:5432/sales", 422) from error
    kind = _SCHEMES.get(parsed.drivername)
    if kind is None:
        raise ServiceError("Supported databases: PostgreSQL (postgresql://…) and MySQL (mysql://…).", 422)
    if kind == "sqlite" and not get_settings().data_sources_allow_sqlite:
        raise ServiceError("SQLite files can't be connected on this server.", 422)
    return kind, parsed.set(drivername=KINDS[kind])


def _check_host(kind: str, url: URL, ssh: dict[str, Any] | None = None) -> None:
    """Refuse unencrypted connections (see _check_tls) and local/private addresses in production (they would
    reach Hephaestus's own network). Through an SSH bastion (services/tunnels.py) the database address is INSIDE the
    company network by design and the traffic is encrypted by SSH; the bastion's own address is checked there."""
    if ssh:
        return
    _check_tls(kind, url)
    settings = get_settings()
    if kind == "sqlite" or settings.data_sources_allow_private or settings.app_env != "production":
        return
    host = url.host or ""
    if not host:
        raise ServiceError("The database address needs a host name.", 422)
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, url.port or 5432, type=socket.SOCK_STREAM)}
    except socket.gaierror as error:
        raise ServiceError(f"The host '{host}' could not be found.", 422) from error
    for address in addresses:
        if not ipaddress.ip_address(address.split("%", 1)[0]).is_global:
            raise ServiceError("This database is on a private/local address. Ask the Hephaestus admin to allow "
                               "private databases (DATA_SOURCES_ALLOW_PRIVATE) if it runs inside your network.", 422)


TLS_SSLMODES = {"require", "verify-ca", "verify-full"}


def _is_private_host(host: str, port: int) -> bool:
    """True when every address of the host is local or private (this machine, Docker, a company LAN)."""
    if not host:
        return True
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except socket.gaierror:
        return False  # unknown names count as public: the TLS rule then applies
    return all(not ipaddress.ip_address(a.split("%", 1)[0]).is_global for a in addresses)


def _check_tls(kind: str, url: URL) -> None:
    """Company data must travel encrypted. PostgreSQL needs sslmode=require/verify-ca/verify-full, MySQL ssl_ca or
    ssl_verify_cert. Without TLS only a database on a private/local network in development is accepted (local
    demos, Docker); production always needs TLS unless DATA_SOURCES_REQUIRE_TLS=false."""
    settings = get_settings()
    if kind not in ("postgres", "mysql") or not settings.data_sources_require_tls:
        return
    query = {k.lower(): str(v[0] if isinstance(v, tuple) else v).lower() for k, v in url.query.items()}
    if kind == "postgres":
        encrypted = query.get("sslmode") in TLS_SSLMODES
    else:
        encrypted = "ssl_ca" in query or query.get("ssl_verify_cert") in ("true", "1")
    if encrypted:
        return
    if settings.app_env != "production" and _is_private_host(url.host or "", url.port or (5432 if kind == "postgres" else 3306)):
        return
    example = "?sslmode=verify-full" if kind == "postgres" else "?ssl_ca=/path/to/ca.pem&ssl_verify_cert=true"
    raise ServiceError("This database connection is not encrypted. Company data must travel over TLS: add "
                       f"{example} to the address (ask the database admin for the server certificate).", 422)


def safe_label(kind: str, url: URL) -> str:
    """What the UI shows instead of the address: kind · host/database (never the user or password)."""
    if kind == "sqlite":
        return "sqlite · " + (url.database or "").replace("\\", "/").rsplit("/", 1)[-1]
    return f"{kind} · {url.host or '?'}{':' + str(url.port) if url.port else ''}/{url.database or ''}"


def _engine(kind: str, url: URL) -> Engine:
    """A one-off, read-only engine (no pool: company databases are queried rarely, never kept open)."""
    timeout = get_settings().data_source_query_timeout_seconds
    if url.host == "localhost":
        # Windows tries IPv6 (::1) first; a database listening only on IPv4 then costs a 10 s connect timeout
        # on EVERY query. 127.0.0.1 is the same machine without the wait.
        url = url.set(host="127.0.0.1")
    if kind == "postgres":
        return create_engine(url, poolclass=NullPool, connect_args={
            "connect_timeout": 10,
            "options": f"-c default_transaction_read_only=on -c statement_timeout={timeout * 1000}",
        })
    if kind == "mysql":
        return create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 10, "read_timeout": timeout})
    # sqlite (tests/demos): open the file itself read-only
    path = (url.database or "").replace("\\", "/")
    return create_engine(f"sqlite:///file:{path}?mode=ro&uri=true", poolclass=NullPool)


def _friendly_error(error: Exception) -> str:
    """Database errors -> one short line, without the address or password."""
    original = getattr(error, "orig", None) or error
    message = str(original).strip().splitlines()[0] if str(original).strip() else type(original).__name__
    if isinstance(error, NoSuchModuleError) or "No module named" in message:
        return "This database type needs a driver that is not installed on the server (MySQL: pip install pymysql)."
    message = re.sub(r"\w+://[^\s@]+@", "<hidden>@", message)  # just in case a driver echoes the address
    return message[:300]


# ------------------------------------------------------------------ reading data


def check_read_only_sql(sql: str) -> str:
    """One read-only statement, or a clear error. (The read-only connection is the real lock; this is the
    friendly first check.)"""
    cleaned = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S).strip().rstrip(";").strip()
    if not cleaned:
        raise ServiceError("The query is empty.", 422)
    # look for a second statement OUTSIDE quoted text ('a; b' inside a string is fine)
    outside_quotes = re.sub(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|\$\$.*?\$\$", "''", cleaned, flags=re.S)
    if ";" in outside_quotes:
        raise ServiceError("Only one query at a time, please (remove the extra ';').", 422)
    first = re.match(r"[\s(]*([A-Za-z]+)", cleaned)
    if not first or first.group(1).lower() not in ALLOWED_FIRST_WORDS:
        raise ServiceError("Only reading is allowed: the query must start with SELECT or WITH. "
                           "Hephaestus never changes company data.", 422)
    return cleaned


def _cell(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, decimal.Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<{len(bytes(value))} bytes>"
    text_value = str(value)
    return text_value if len(text_value) <= MAX_CELL_CHARS else text_value[:MAX_CELL_CHARS] + "…"


def ssh_of(record: DataSourceRecord) -> dict[str, Any] | None:
    """The record's SSH bastion settings (decrypted, private key included) - for connecting only, never returned."""
    from .tunnels import load

    return load(getattr(record, "encrypted_ssh", None))


@contextmanager
def connected_engine(kind: str, url: URL, ssh: dict[str, Any] | None = None, *, factory=None) -> Iterator[Engine]:
    """A one-off engine, through the SSH bastion when there is one; tunnel and engine are closed afterwards."""
    from .tunnels import open_route

    with open_route(url, ssh) as routed:
        engine = (factory or _engine)(kind, routed)
        try:
            yield engine
        finally:
            engine.dispose()


def _run_select(kind: str, url: URL, sql: str, params: dict[str, Any] | None, max_rows: int,
                ssh: dict[str, Any] | None = None) -> dict[str, Any]:
    with connected_engine(kind, url, ssh) as engine, engine.connect() as connection:
        if kind == "mysql":
            timeout_ms = get_settings().data_source_query_timeout_seconds * 1000
            connection.execute(text(f"SET SESSION max_execution_time = {int(timeout_ms)}"))
            connection.execute(text("SET SESSION TRANSACTION READ ONLY"))
        result = connection.execute(text(sql), params or {})
        columns = list(result.keys())
        rows = result.fetchmany(max_rows + 1)
        connection.rollback()  # nothing to keep - and never commit anything
    truncated = len(rows) > max_rows
    records = [{col: _cell(value) for col, value in zip(columns, row)} for row in rows[:max_rows]]
    return {"columns": columns, "rows": records, "row_count": len(records), "truncated": truncated}


def _read_schema(kind: str, url: URL, only_schema: str | None = None, ssh: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tables and columns. `only_schema`: a provisioned store lists its own schema only (Postgres shows every
    schema's table names to any login, and Hephaestus's own table names are nobody's business)."""
    tables: list[dict[str, Any]] = []
    with connected_engine(kind, url, ssh) as engine:
        # ONE connection for the whole inspection: with NullPool every inspector call would otherwise open a new
        # connection (slow on Windows, where "localhost" tries IPv6 first; 9 tables took > 90 s).
        with engine.connect() as connection:
            inspector = inspect(connection)
            schemas = [None] if kind == "sqlite" else [only_schema] if only_schema else [
                s for s in inspector.get_schema_names() if s not in SYSTEM_SCHEMAS and not s.startswith("pg_")]
            if kind == "postgres" and not only_schema:
                # Postgres shows every schema's table names to any login; list only the schemas this login may use
                # (e.g. a client's raw tables behind masking views stay out of the agents' table list)
                schemas = [s for s in schemas if connection.execute(
                    text("SELECT has_schema_privilege(:s, 'USAGE')"), {"s": s}).scalar()]
            for schema in schemas:
                for name in sorted(inspector.get_table_names(schema=schema) + inspector.get_view_names(schema=schema)):
                    if len(tables) >= MAX_TABLES:
                        break
                    columns = [{"name": c["name"], "type": str(c["type"])}
                               for c in inspector.get_columns(name, schema=schema)]
                    full = name if schema in (None, "public", only_schema) else f"{schema}.{name}"
                    tables.append({"name": full, "columns": columns})
            connection.rollback()
    return {"tables": tables, "truncated": len(tables) >= MAX_TABLES}


# ------------------------------------------------------------------ records


def source_to_dict(record: DataSourceRecord) -> dict[str, Any]:
    kind, url = ("duckdb", None) if record.kind == "duckdb" else _parse(decrypt_value(record.encrypted_url))
    tables = (record.schema_cache or {}).get("tables") or []
    if record.mode == "provisioned":
        from .data_stores import store_label
    dictionary = record.dictionary or {}
    return {
        "id": record.id, "workspace_id": record.workspace_id, "name": record.name, "kind": record.kind,
        "description": record.description, "max_rows": record.max_rows,
        "address": store_label(record) if record.mode == "provisioned" else safe_label(kind, url),
        "table_count": len(tables), "last_tested_at": record.last_tested_at, "last_error": record.last_error,
        "created_at": record.created_at, "dictionary": dictionary, "mode": record.mode,
        "writes_enabled": bool(record.encrypted_write_url),  # a write login is saved (never shown)
        "ssh": _ssh_view(record),  # bastion host/user/fingerprint + Hephaestus's PUBLIC key; never the private key
        "secrets_changed_at": record.secrets_changed_at, "rotation_due": _rotation_due(record.secrets_changed_at)
        if record.mode != "provisioned" else False,   # a store's logins are Hephaestus's own
        # re-checked on every read, so a renamed table/column shows up as soon as "Test connection" refreshes
        "dictionary_warnings": validate_dictionary(dictionary, record.schema_cache)[1] if dictionary else [],
    }


# ------------------------------------------------------------------ data dictionary

DICTIONARY_KEYS = {"today", "timezone", "currency", "policies", "concepts", "notes", "sensitive_data", "masking",
                   "unmasked_roles", "audit_id_columns", "writable"}
UNMASKABLE_ROLES = ("owner", "editor")
PEOPLE_CONCEPTS = ("customer", "vendor", "employee", "patient", "clinician")  # whose records an access log names  # people who may see real values in 'Try a query'; workflows/AI never do
_PLAIN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _columns_by_table(schema_cache: dict[str, Any] | None) -> dict[str, set[str]]:
    tables = (schema_cache or {}).get("tables") or []
    return {t["name"].lower().removeprefix("public."): {c["name"].lower() for c in t["columns"]} for t in tables}


def validate_dictionary(raw: Any, schema_cache: dict[str, Any] | None) -> tuple[dict[str, Any], list[str]]:
    """Checks a data dictionary. Structural mistakes -> ServiceError (422); things that don't match the real
    database (unknown table / column / concept) -> warnings, shown on the Company data page.

    Shape: {"today": "2026-11-12", "currency": "INR", "policies": {"name": "value"}, "notes": "...",
            "concepts": {"customer_payment": {"table": "receipts", "columns": {"amount": "amount_inr"},
                                              "where": "optional filter, e.g. VCH_TYPE = 'Receipt'", "notes": "..."}}}
    """
    if not isinstance(raw, dict):
        raise ServiceError("The data dictionary must be an object (JSON with { }).", 422)
    unknown_keys = set(raw) - DICTIONARY_KEYS
    if unknown_keys:
        raise ServiceError(f"Unknown data dictionary parts: {sorted(unknown_keys)}. Use {sorted(DICTIONARY_KEYS)}.", 422)
    warnings: list[str] = []
    cleaned: dict[str, Any] = {}
    if raw.get("today"):
        try:
            cleaned["today"] = dt.date.fromisoformat(str(raw["today"])).isoformat()
        except ValueError as error:
            raise ServiceError("today must be a date like 2026-11-12 (or leave it out to use the real date).", 422) from error
    if raw.get("timezone"):
        if not is_timezone(str(raw["timezone"])):
            raise ServiceError(f"'{raw['timezone']}' is not a time zone - use a name like America/New_York.", 422)
        cleaned["timezone"] = str(raw["timezone"])
    if "sensitive_data" in raw:  # personal / health / financial data - see services/sensitive.py
        if not isinstance(raw["sensitive_data"], bool):
            raise ServiceError("sensitive_data must be true or false.", 422)
        cleaned["sensitive_data"] = raw["sensitive_data"]
    audit_ids = raw.get("audit_id_columns") or []
    if not isinstance(audit_ids, list) or not all(isinstance(c, str) and _PLAIN_NAME.fullmatch(c) for c in audit_ids):
        raise ServiceError('audit_id_columns must be a list of column names, e.g. ["customer_id", "account_no"].', 422)
    if audit_ids:
        cleaned["audit_id_columns"] = [c.lower() for c in audit_ids][:10]
    if raw.get("currency"):
        cleaned["currency"] = str(raw["currency"])[:10]
    if raw.get("notes"):
        cleaned["notes"] = str(raw["notes"])[:4000]
    policies = raw.get("policies") or {}
    if not isinstance(policies, dict):
        raise ServiceError("policies must be an object of name: value pairs.", 422)
    cleaned["policies"] = {str(k)[:100]: str(v)[:500] for k, v in policies.items()}
    concepts = raw.get("concepts") or {}
    if not isinstance(concepts, dict):
        raise ServiceError("concepts must be an object of concept name: {table, columns, notes}.", 422)
    columns = _columns_by_table(schema_cache)
    cleaned["concepts"] = {}
    for name, mapping in concepts.items():
        if not isinstance(mapping, dict) or not str(mapping.get("table") or "").strip():
            raise ServiceError(f"Concept '{name}' needs at least a table.", 422)
        if name not in CONCEPTS:
            warnings.append(f"'{name}' is not a standard concept - role agents will not ask for it.")
        table = str(mapping["table"]).strip()
        mapped_columns = mapping.get("columns") or {}
        if not isinstance(mapped_columns, dict):
            raise ServiceError(f"Concept '{name}': columns must be an object of field: column name.", 422)
        entry: dict[str, Any] = {"table": table, "columns": {str(k): str(v) for k, v in mapped_columns.items()}}
        if mapping.get("where"):
            # one-big-table ERPs (Tally vouchers, SAP BSEG): the concept is a FILTER on a shared table,
            # e.g. customer_payment = VOUCHER_HDR WHERE VCH_TYPE = 'Receipt'
            entry["where"] = str(mapping["where"])[:500]
        if mapping.get("notes"):
            entry["notes"] = str(mapping["notes"])[:1000]
        table_key = table.lower().removeprefix("public.")
        if columns and table_key not in columns:
            warnings.append(f"'{name}': table '{table}' does not exist in this database.")
        elif columns:
            for field, column in entry["columns"].items():
                # a value may be an expression ("debit - credit"); only plain column names are checked
                if _PLAIN_NAME.fullmatch(column) and column.lower() not in columns[table_key]:
                    warnings.append(f"'{name}.{field}': column '{column}' is not in table '{table}'.")
        cleaned["concepts"][name] = entry
    try:
        masking = validate_masking(raw.get("masking"))
    except ValueError as error:
        raise ServiceError(str(error), 422) from error
    if masking:
        cleaned["masking"] = masking
        known = {c for cols in columns.values() for c in cols}
        for column in sorted(set(masking) - known if known else set()):
            warnings.append(f"masking: no table has a column '{column}' - check the name.")
    roles = raw.get("unmasked_roles") or []
    if not isinstance(roles, list) or any(r not in UNMASKABLE_ROLES for r in roles):
        raise ServiceError(f"unmasked_roles must be a list of {', '.join(UNMASKABLE_ROLES)} (or empty).", 422)
    if roles:
        cleaned["unmasked_roles"] = sorted(set(roles))
    if raw.get("writable"):
        from .data_writes import validate_writable  # #10 Update records

        cleaned["writable"] = validate_writable(raw["writable"], schema_cache)
    return cleaned, warnings


def _load(db: Session, source_id: int) -> DataSourceRecord:
    record = db.get(DataSourceRecord, source_id)
    if record is None or record.deleted_at is not None:
        raise NotFound("Database not found.")
    return record


_DATA_KEY = {"viewer": "build.data.view", "editor": "build.data.write", "owner": "build.data.manage"}


def get_source(db: Session, user_id: int | None, source_id: int, role: str = "viewer") -> DataSourceRecord:
    record = _load(db, source_id)
    require(db, user_id, record.workspace_id, _DATA_KEY[role])
    return record


def list_sources(db: Session, user_id: int | None, workspace_id: int) -> list[DataSourceRecord]:
    require(db, user_id, workspace_id, "build.data.view")
    return list(db.scalars(select(DataSourceRecord).where(DataSourceRecord.workspace_id == workspace_id,
                                                          DataSourceRecord.deleted_at.is_(None))
                           .order_by(DataSourceRecord.name)))


def _clean_max_rows(value: Any) -> int:
    ceiling = get_settings().data_source_max_rows
    try:
        number = int(value)
    except (TypeError, ValueError) as error:
        raise ServiceError("max_rows must be a whole number.", 422) from error
    if not 1 <= number <= ceiling:
        raise ServiceError(f"max_rows must be between 1 and {ceiling}.", 422)
    return number


def _rotation_due(changed_at: Any) -> bool:
    from .rotation import is_due

    return is_due(changed_at)


def _ssh_view(record: DataSourceRecord) -> dict[str, Any] | None:
    from .tunnels import public_view

    try:
        return public_view(ssh_of(record))
    except ServiceError:
        return {"error": "The SSH settings could not be read."}


def _ssh_from_request(raw: Any, current: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """{"host", "port", "user", "host_key_fingerprint", "key_token"?} -> settings to store. Without a key_token the
    current key stays (changing host/user/fingerprint only)."""
    from .tunnels import clean_ssh, private_key_from_token

    if raw in (None, {}, False):
        return None
    if not isinstance(raw, dict):
        raise ServiceError("SSH settings must be a set of fields.", 422)
    if raw.get("key_token"):
        private = private_key_from_token(str(raw["key_token"]))
    elif current:
        private = current["private_key"]
    else:
        raise ServiceError("Generate Hephaestus's SSH key first, and give its public key to IT.", 422)
    return clean_ssh(raw, private_key=private)


def create_source(db: Session, user_id: int | None, workspace_id: int, *, name: str, url: str,
                  description: str = "", max_rows: Any = 200, ssh: Any = None) -> DataSourceRecord:
    """Owners only. Tests the connection and reads the table list before saving anything. `ssh`: reach the database
    through the company's SSH bastion (services/tunnels.py)."""
    from .tunnels import store

    require(db, user_id, workspace_id, "build.data.manage")
    if not name.strip():
        raise ServiceError("Give the database a name, e.g. 'Customer database'.", 422)
    kind, parsed = _parse(url)
    route = _ssh_from_request(ssh)
    if route and kind == "sqlite":
        raise ServiceError("An SSH bastion is for PostgreSQL and MySQL databases.", 422)
    _check_host(kind, parsed, route)
    try:
        schema = _read_schema(kind, parsed, ssh=route)
    except (SQLAlchemyError, DBAPIError, OSError) as error:
        raise ServiceError(f"Could not connect: {_friendly_error(error)}", 422) from error
    record = DataSourceRecord(
        workspace_id=workspace_id, name=name.strip()[:200], kind=kind, description=description.strip()[:4000],
        encrypted_url=encrypt_value(url.strip()), max_rows=_clean_max_rows(max_rows), schema_cache=schema,
        last_tested_at=now_utc(), created_by=user_id, encrypted_ssh=store(route),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update_source(db: Session, user_id: int | None, source_id: int, changes: dict[str, Any]) -> DataSourceRecord:
    record = get_source(db, user_id, source_id, "owner")
    if record.mode == "provisioned" and (changes.get("url") or "write_url" in changes):
        raise ServiceError("A Hephaestus store's logins are managed by Hephaestus and can't be changed.", 422)
    if "name" in changes and str(changes["name"]).strip():
        record.name = str(changes["name"]).strip()[:200]
    if "description" in changes:
        record.description = str(changes["description"] or "").strip()[:4000]
    if "max_rows" in changes:
        record.max_rows = _clean_max_rows(changes["max_rows"])
    if "dictionary" in changes:
        record.dictionary = (validate_dictionary(changes["dictionary"], record.schema_cache)[0]
                             if changes["dictionary"] else None)
        from .ontology import ensure_for_workspace, owned_parts, owned_writable

        ensure_for_workspace(db, record.workspace_id)  # first save after the upgrade: the ontology takes them over
        owned = owned_parts(db, record)
        if owned is not None:  # where each object type lives, and its masks, are the ontology's to say
            from .objects import stricter

            concepts, masks = owned
            dictionary = dict(record.dictionary or {})
            dictionary["concepts"] = concepts
            masking = dict(dictionary.get("masking") or {})
            for column, mode in masks.items():  # the stricter of the owner's rule and the ontology's
                masking[column] = stricter(masking.get(column), mode)
            writable = owned_writable(db, record)  # a store's action columns stay writable
            if writable:
                dictionary["writable"] = {**(dictionary.get("writable") or {}), **writable}
            if masking:
                dictionary["masking"] = masking
            record.dictionary = dictionary
    if "write_url" in changes:
        from .data_writes import set_write_url

        set_write_url(record, changes["write_url"] or None)
        record.secrets_changed_at = now_utc()
    if "ssh" in changes:   # add, change (a new key token = key rotation) or remove the SSH bastion
        from .tunnels import store

        route = _ssh_from_request(changes["ssh"], ssh_of(record))
        if not changes.get("url"):   # the new route must work before it is kept
            kind, parsed = _parse(decrypt_value(record.encrypted_url))
            _check_host(kind, parsed, route)
            try:
                _read_schema(kind, parsed, record.store_ref, ssh=route)
            except (SQLAlchemyError, DBAPIError, OSError) as error:
                raise ServiceError(f"Could not connect with the new SSH settings: {_friendly_error(error)}", 422) from error
        record.encrypted_ssh = store(route)
        record.secrets_changed_at = now_utc()
    if changes.get("url"):
        kind, parsed = _parse(str(changes["url"]))
        _check_host(kind, parsed, ssh_of(record))
        record.kind, record.encrypted_url = kind, encrypt_value(str(changes["url"]).strip())
        record.secrets_changed_at = now_utc()   # a new login (password) - the rotation clock starts again
        refresh_schema(db, record)
    db.commit()
    db.refresh(record)
    if "dictionary" in changes or changes.get("url"):  # masks or tables may have changed: refresh the graph copy
        from . import graph_sync

        graph_sync.safe_schedule(record.workspace_id)
    return record


def delete_source(db: Session, user_id: int | None, source_id: int, confirm_name: Any = None) -> DataSourceRecord:
    record = get_source(db, user_id, source_id, "owner")
    if record.mode == "provisioned":  # holds data only Hephaestus has: name to confirm, purged later
        from .data_stores import delete_store

        from .ontology import forget_database

        forget_database(db, record)
        return delete_store(db, user_id, record, confirm_name)
    from .ontology import forget_database

    forget_database(db, record)
    db.delete(record)
    db.commit()
    return record


def refresh_schema(db: Session, record: DataSourceRecord) -> DataSourceRecord:
    """'Test connection': re-reads tables/columns; remembers the error instead of failing."""
    if record.kind == "duckdb":
        from .data_stores import duckdb_schema

        try:
            record.schema_cache, record.last_error = duckdb_schema(record), None
        except Exception as error:  # noqa: BLE001 - shown on the store, like a failed connection
            record.last_error = (str(error).strip().splitlines() or [type(error).__name__])[0][:300]
        record.last_tested_at = now_utc()
        db.commit()
        db.refresh(record)
        return record
    kind, parsed = _parse(decrypt_value(record.encrypted_url))
    try:
        if record.mode != "provisioned":  # a store lives on Hephaestus's own server, which is never "outside"
            _check_host(kind, parsed, ssh_of(record))
        record.schema_cache, record.last_error = _read_schema(kind, parsed, record.store_ref, ssh=ssh_of(record)), None
    except ServiceError as error:
        record.last_error = error.message
    except (SQLAlchemyError, DBAPIError, OSError) as error:
        record.last_error = _friendly_error(error)
    record.last_tested_at = now_utc()
    db.commit()
    db.refresh(record)
    return record


def run_query(record: DataSourceRecord, sql: str, params: dict[str, Any] | None = None,
              max_rows: int | None = None, *, unmasked: bool = False) -> dict[str, Any]:
    """Runs one read-only query. Values from workflows go in `params` (:name placeholders) - never pasted into SQL.

    Sensitive columns listed in the dictionary's "masking" are masked (agentforge_core/masking.py) unless
    `unmasked` (a person whose role the dictionary allows). Workflows and AI agents always get masked values."""
    cleaned = check_read_only_sql(sql)
    limit = min(max_rows or record.max_rows, record.max_rows)
    if record.kind == "duckdb":
        from .data_stores import duckdb_select

        try:
            result = duckdb_select(record, cleaned, params, limit)
        except Exception as error:  # duckdb.Error and friends: one short line, like the other databases
            if isinstance(error, ServiceError):
                raise
            message = str(error).strip().splitlines()[0][:300] if str(error).strip() else type(error).__name__
            raise ServiceError(f"The database said: {message}", 422) from error
        return result if unmasked else _mask_result(record, cleaned, result)
    kind, parsed = _parse(decrypt_value(record.encrypted_url))
    route = ssh_of(record)
    if record.mode != "provisioned":
        _check_host(kind, parsed, route)
    try:
        result = _run_select(kind, parsed, cleaned, params, limit, ssh=route)
        return result if unmasked else _mask_result(record, cleaned, result)
    except (SQLAlchemyError, DBAPIError, OSError) as error:
        message = _friendly_error(error)
        if "read-only" in message.lower() or "read only" in message.lower():
            message = "Only reading is allowed - Hephaestus never changes company data."
        raise ServiceError(f"The database said: {message}", 422) from error


def _mask_result(record: DataSourceRecord, sql: str, result: dict[str, Any]) -> dict[str, Any]:
    dictionary = record.dictionary or {}
    masking = dictionary.get("masking") or {}
    if not masking:
        return result
    by_table = _columns_by_table(record.schema_cache)
    real = {c for cols in by_table.values() for c in cols}
    masked_tables = {table for table, cols in by_table.items() if any(c.lower() in masking for c in cols)}
    problem = evasion_problem(sql, result["columns"], masking, real, masked_tables)
    if problem:
        raise ServiceError(problem, 422)
    today = parse_today(dictionary)
    return {**result, "masked_columns": mask_rows(result["rows"], masking, today)}


def parse_today(dictionary: dict[str, Any]) -> dt.date:
    return dt.date.fromisoformat(dictionary["today"]) if dictionary.get("today") else today_in(dictionary.get("timezone"))


def access_details(record: DataSourceRecord, sql: str, result: dict[str, Any], **extra: Any) -> dict[str, Any] | None:
    """Field-access audit for sensitive databases: which columns (and whose records - customer, employee, patient
    ids ...) were read, never the values. None when the database is not marked sensitive (no flag, no masking).

    Whose records: the dictionary's audit_id_columns, else the id columns mapped for the people concepts."""
    dictionary = record.dictionary or {}
    if not (dictionary.get("sensitive_data") or dictionary.get("masking")):
        return None
    id_columns = {c.lower() for c in dictionary.get("audit_id_columns") or []} or {
        str((entry.get("columns") or {}).get("id") or "").lower()
        for name, entry in (dictionary.get("concepts") or {}).items() if name in PEOPLE_CONCEPTS} - {""}
    present = [c for c in result["columns"] if c.lower() in id_columns]
    ids = sorted({f"{c}:{r[c]}" if len(present) > 1 else str(r[c]) for r in result["rows"] for c in present
                  if r.get(c) is not None})
    return {"name": record.name, "columns": result["columns"][:100], "masked": result.get("masked_columns", []),
            "unmasked": result.get("masked_columns") is None and bool(dictionary.get("masking")),
            "rows": result["row_count"], "record_ids": ids[:50], "record_count": len(ids), "sql": sql[:1000], **extra}


def describe_tables(record: DataSourceRecord, table: str | None = None, only: list[str] | None = None,
                    concepts: list[str] | None = None) -> dict[str, Any]:
    """What an agent sees: the data dictionary (today, policies, where each business concept lives) and tables.

    only = explicit table focus; concepts = a role's business concepts (Treasury: customer_payment,
    bank_statement_line ...) resolved to THIS company's tables through its data dictionary. Either keeps a role on
    its ~12 tables of a 73-table database. Names match with or without 'public.'.
    """
    tables = (record.schema_cache or {}).get("tables") or []
    dictionary = record.dictionary or {}
    mapped = dictionary.get("concepts") or {}
    if concepts:
        mapped = {name: entry for name, entry in mapped.items() if name in set(concepts)}
    if only or concepts:
        wanted_names = {name.strip().lower().removeprefix("public.") for name in (only or [])}
        wanted_names |= {entry["table"].strip().lower().removeprefix("public.") for entry in mapped.values()}
        tables = [t for t in tables if t["name"].lower().removeprefix("public.") in wanted_names]
    if table:
        wanted = table.strip().lower()
        match = next((t for t in tables if t["name"].lower() in (wanted, f"public.{wanted}")), None)
        if match is None:
            raise ServiceError(f"There is no table called '{table}'. Use list_tables to see the names.", 422)
        return {"table": match["name"], "columns": match["columns"]}
    result: dict[str, Any] = {"database": record.name, "description": record.description,
                              "today": dictionary.get("today") or today_in(dictionary.get("timezone")).isoformat(),
                              "timezone": dictionary.get("timezone") or DEFAULT_TIMEZONE,
                              "currency": dictionary.get("currency"), "policies": dictionary.get("policies") or {},
                              "notes": dictionary.get("notes"), "concepts": mapped,
                              # values in these columns come back masked (initials, age, last 4 ...)
                              "masked_columns": dictionary.get("masking") or {},
                              "tables": [{"name": t["name"], "columns": [c["name"] for c in t["columns"]]} for t in tables]}
    if concepts:
        result["concepts_not_in_this_database"] = sorted(set(concepts) - set(mapped))
    return {k: v for k, v in result.items() if v not in (None, "", {}, [])}


def _saved_definition(db: Session, workflow_id: str | None) -> dict[str, Any]:
    """The saved workflow version the run started from (what a person wrote and saved)."""
    from ..models import GraphVersionRecord

    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None:
        raise Forbidden("The run is unknown, so it can't read company data.")
    saved = db.query(GraphVersionRecord).filter_by(graph_id=graph.id, version=run.graph_version).one_or_none()         if run.graph_version is not None else None
    return (saved.definition if saved else graph.definition) or {}


def check_query_was_written_by_a_person(db: Session, workflow_id: str | None, sql: str) -> None:
    """AI agents never write queries: a workflow may run only SQL a person saved in it (fill-ins: one plain value)."""
    from agentforge_core.agent_rules import NO_AI_SQL_MESSAGE, query_is_saved, saved_queries

    if not query_is_saved(sql, saved_queries(_saved_definition(db, workflow_id))):
        raise Forbidden(NO_AI_SQL_MESSAGE)


def check_write_is_a_workflow_step(db: Session, workflow_id: str | None, block_id: str) -> None:
    """Writes come only from a FIXED 'Update records' step of the saved workflow version the run started from -
    never from a tool an AI agent called (agents only read; agentforge_core/agent_rules.py)."""
    from agentforge_core.agent_rules import AGENT_TOOL_ID_PREFIX, AGENT_WRITE_TOOL_TYPES, READ_ONLY_MESSAGE

    from ..models import GraphVersionRecord

    if not block_id or block_id.startswith(AGENT_TOOL_ID_PREFIX):
        raise Forbidden(READ_ONLY_MESSAGE)
    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None:
        raise Forbidden("The run is unknown, so it can't change company data.")
    saved = db.query(GraphVersionRecord).filter_by(graph_id=graph.id, version=run.graph_version).one_or_none() \
        if run.graph_version is not None else None
    definition = (saved.definition if saved else graph.definition) or {}
    nodes = definition.get("nodes") or []
    steps = nodes.values() if isinstance(nodes, dict) else nodes
    if not any(isinstance(n, dict) and n.get("id") == block_id and n.get("type") in AGENT_WRITE_TOOL_TYPES
               for n in steps):
        raise Forbidden(READ_ONLY_MESSAGE)


def check_source_for_run(db: Session, source_id: int, workflow_id: str | None) -> DataSourceRecord:
    """A workflow run may only use databases of its own workspace (same rule as saved keys)."""
    record = _load(db, source_id)
    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none() if workflow_id else None
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None:
        raise Forbidden("The run is unknown, so it can't read company data.")
    if graph.workspace_id != record.workspace_id:
        raise Forbidden("This database belongs to another workspace.")
    return record
