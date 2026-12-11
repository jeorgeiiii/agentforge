"""Loading a CSV, Excel or Parquet file into a store Hephaestus provisioned (data stores, slice 2).

The file is first parsed into a private, temporary DuckDB database (only Hephaestus's own statements run there,
on the one uploaded file), with column names cleaned and types detected. From there it is copied into the store
in ONE transaction: a failed import leaves the store exactly as it was. Connected (company) databases never
receive imports: Hephaestus does not change company data that way.
"""

from __future__ import annotations

import contextlib
import csv
import io
import os
import re
import shutil
import tempfile
import threading
import unicodedata
import zipfile
from collections.abc import Iterator
from typing import Any

from sqlalchemy.orm import Session

from ..models import DataSourceRecord
from .common import ServiceError
from .permissions import require

MAX_ROWS = 1_000_000
MAX_COLUMNS = 300
MAX_XLSX_UNPACKED = 200 * 1024 * 1024
IMPORT_TIMEOUT_SECONDS = 600  # parsing, and the COPY into PostgreSQL (store roles otherwise stop at the query timeout)
_LOCKS: dict[int, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


@contextlib.contextmanager
def _one_import_at_a_time(db: Session, record: DataSourceRecord) -> Iterator[None]:
    """A DuckDB store is a file that each import downloads, changes and uploads whole: two at once would lose one.
    A lock per store in this process, plus a row lock on the store's record (Postgres) across API processes."""
    from sqlalchemy import select

    with _LOCKS_GUARD:
        lock = _LOCKS.setdefault(record.id, threading.Lock())
    with lock:
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            db.execute(select(DataSourceRecord.id).where(DataSourceRecord.id == record.id).with_for_update())
        yield
MODES = ("create", "replace", "append")
_FORMATS = {".csv": "csv", ".tsv": "csv", ".txt": "csv", ".parquet": "parquet", ".xlsx": "xlsx"}
# DuckDB type (prefix) -> PostgreSQL type; anything else is stored as text
_PG_TYPES = [("BIGINT", "bigint"), ("INTEGER", "bigint"), ("SMALLINT", "bigint"), ("TINYINT", "bigint"),
             ("UBIGINT", "numeric"), ("HUGEINT", "numeric"), ("UINTEGER", "bigint"), ("USMALLINT", "bigint"),
             ("UTINYINT", "bigint"), ("DOUBLE", "double precision"), ("FLOAT", "double precision"),
             ("DECIMAL", "numeric"), ("BOOLEAN", "boolean"), ("DATE", "date"),
             ("TIMESTAMP WITH TIME ZONE", "timestamptz"), ("TIMESTAMP", "timestamp"), ("TIME", "time")]


def clean_identifier(name: Any, taken: set[str]) -> str:
    """A safe, readable SQL name: lowercase letters, digits and _, at most 63 characters, unique in `taken`."""
    text = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_") or "column"
    if text[0].isdigit():
        text = f"c_{text}"
    text = text[:63]
    candidate, n = text, 1
    while candidate in taken:
        n += 1
        suffix = f"_{n}"
        candidate = text[:63 - len(suffix)] + suffix
    taken.add(candidate)
    return candidate


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _xlsx_to_csv(data: bytes, sheet: str | None, out_path: str) -> None:
    import openpyxl

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(info.file_size for info in archive.infolist()) > MAX_XLSX_UNPACKED:
                raise ServiceError("This Excel file is too large once unpacked; save the sheet as CSV instead.", 422)
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except ServiceError:
        raise
    except Exception as error:  # noqa: BLE001 - any parse failure is one clear message
        raise ServiceError("This Excel file could not be read. Save it as .xlsx (or CSV) and try again.", 422) from error
    if sheet and sheet not in book.sheetnames:
        raise ServiceError(f"The workbook has no sheet named '{sheet}'. Sheets: {', '.join(book.sheetnames)}.", 422)
    rows = book[sheet] if sheet else book.worksheets[0]
    with open(out_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        for count, row in enumerate(rows.iter_rows(values_only=True)):
            if count > MAX_ROWS + 1:
                raise ServiceError(f"A file can hold up to {MAX_ROWS:,} rows.", 422)
            row = list(row)
            while row and row[-1] is None:  # empty cells at the end of a row are not columns
                row.pop()
            if len(row) > MAX_COLUMNS:
                raise ServiceError(f"A table can have up to {MAX_COLUMNS} columns.", 422)
            writer.writerow(["" if v is None else v.isoformat() if hasattr(v, "isoformat") else v for v in row])


class Staged:
    """The parsed file in a temporary DuckDB database: table `incoming`, cleaned columns, detected types."""

    def __init__(self, folder: str, path: str, columns: list[tuple[str, str]], rows: int):
        self.folder, self.path, self.columns, self.rows = folder, path, columns, rows

    def close(self) -> None:
        shutil.rmtree(self.folder, ignore_errors=True)


def stage_file(data: bytes, filename: str, sheet: str | None = None) -> Staged:
    import duckdb

    ext = os.path.splitext(filename or "")[1].lower()
    fmt = _FORMATS.get(ext)
    if fmt is None:
        raise ServiceError("Import a CSV, Excel (.xlsx) or Parquet file.", 422)
    if not data:
        raise ServiceError("The file is empty.", 422)
    folder = tempfile.mkdtemp(prefix="hs-import-")
    try:
        source = os.path.join(folder, "upload" + (".csv" if fmt == "xlsx" else ext))
        if fmt == "xlsx":
            _xlsx_to_csv(data, sheet, source)
        else:
            with open(source, "wb") as handle:
                handle.write(data)
        path = os.path.join(folder, "staging.duckdb")
        conn = duckdb.connect(path, config={"threads": 2, "memory_limit": "1GB", "autoinstall_known_extensions": False,
                                            "autoload_known_extensions": False})
        timer = threading.Timer(IMPORT_TIMEOUT_SECONDS, conn.interrupt)
        timer.start()
        try:
            reader = "read_parquet(?)" if fmt == "parquet" else "read_csv(?, header = true, sample_size = 20000)"
            try:
                if fmt == "parquet":  # the row count is in the file's footer: refuse before unpacking anything
                    declared = conn.execute("select coalesce(sum(num_rows), 0) from parquet_file_metadata(?)",
                                            [source]).fetchone()[0]
                    if declared > MAX_ROWS:
                        raise ServiceError(f"A file can hold up to {MAX_ROWS:,} rows; split it, or import the "
                                           "rest with 'Add rows'.", 422)
                # never more than one row past the limit lands on disk
                conn.execute(f"create table raw as select * from {reader} limit {MAX_ROWS + 1}", [source])
            except duckdb.Error as error:
                raise ServiceError("The file could not be read as a table: "
                                   + (str(error).strip().splitlines() or ["unknown error"])[0][:200], 422) from error
            described = conn.execute("select column_name, data_type from information_schema.columns "
                                     "where table_name = 'raw' order by ordinal_position").fetchall()
            if len(described) > MAX_COLUMNS:
                raise ServiceError(f"A table can have up to {MAX_COLUMNS} columns.", 422)
            rows = conn.execute("select count(*) from raw").fetchone()[0]
            if rows > MAX_ROWS:
                raise ServiceError(f"A file can hold up to {MAX_ROWS:,} rows; split it, or import the rest with "
                                   "'Add rows'.", 422)
            taken: set[str] = set()
            columns = [(clean_identifier(name, taken), kind) for name, kind in described]
            select = ", ".join(f"{_q(old)} as {_q(new)}" for (old, _), (new, _) in zip(described, columns))
            conn.execute(f"create table incoming as select {select} from raw")
            conn.execute("drop table raw")
        finally:
            timer.cancel()
            conn.close()
        return Staged(folder, path, columns, int(rows))
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def _pg_type(duck_type: str) -> str:
    upper = duck_type.upper()
    for prefix, pg in _PG_TYPES:
        if upper.startswith(prefix):
            return pg
    return "text"


def _check_mode(mode: str) -> None:
    if mode not in MODES:
        raise ServiceError("Choose how to import: create a new table, replace a table, or add rows to one.", 422)


def _into_duckdb(record: DataSourceRecord, staged: Staged, table: str, mode: str) -> None:
    import duckdb

    from .data_stores import open_duckdb

    with open_duckdb(record, write=True, allowed_dirs=[staged.folder]) as conn:
        conn.execute("ATTACH ? AS staging (READ_ONLY)", [staged.path])
        exists = conn.execute("select count(*) from information_schema.tables where table_schema = 'main' "
                              "and table_name = ?", [table]).fetchone()[0]
        names = [c for c, _ in staged.columns]
        try:
            conn.execute("BEGIN")
            if mode == "create" and exists:
                raise ServiceError(f"A table named '{table}' already exists. Choose Replace or Add rows.", 409)
            if mode == "append":
                if not exists:
                    raise ServiceError(f"There is no table named '{table}' to add rows to.", 422)
                have = {r[0] for r in conn.execute("select column_name from information_schema.columns "
                                                   "where table_schema = 'main' and table_name = ?", [table]).fetchall()}
                unknown = [c for c in names if c not in have]
                if unknown:
                    raise ServiceError(f"These columns are not in the table '{table}': {', '.join(unknown)}.", 422)
                cols = ", ".join(_q(c) for c in names)
                conn.execute(f"insert into main.{_q(table)} ({cols}) select {cols} from staging.incoming")
            else:
                conn.execute(f"drop table if exists main.{_q(table)}")
                conn.execute(f"create table main.{_q(table)} as select * from staging.incoming")
            conn.execute("COMMIT")
        except Exception as error:
            conn.execute("ROLLBACK")
            conn.execute("DETACH staging")
            if isinstance(error, ServiceError):
                raise
            if isinstance(error, duckdb.Error):
                raise ServiceError("The rows don't fit the table: "
                                   + (str(error).strip().splitlines() or [""])[0][:200], 422) from error
            raise
        conn.execute("DETACH staging")


def _into_postgres(record: DataSourceRecord, staged: Staged, table: str, mode: str) -> None:
    import duckdb
    import psycopg

    from .credentials import decrypt_value

    url = decrypt_value(record.encrypted_write_url).replace("postgresql+psycopg://", "postgresql://", 1)
    names = [c for c, _ in staged.columns]
    source = duckdb.connect(staged.path, read_only=True)
    try:
        with psycopg.connect(url, connect_timeout=10) as conn:  # one transaction; rolled back on any error
            try:
                with conn.cursor() as cur:
                    cur.execute(f"SET LOCAL statement_timeout = {IMPORT_TIMEOUT_SECONDS * 1000}")
                    cur.execute("select column_name from information_schema.columns "
                                "where table_schema = current_schema() and table_name = %s", (table,))
                    have = {r[0] for r in cur.fetchall()}
                    if mode == "create" and have:
                        raise ServiceError(f"A table named '{table}' already exists. Choose Replace or Add rows.", 409)
                    if mode == "append":
                        if not have:
                            raise ServiceError(f"There is no table named '{table}' to add rows to.", 422)
                        unknown = [c for c in names if c not in have]
                        if unknown:
                            raise ServiceError(f"These columns are not in the table '{table}': "
                                               f"{', '.join(unknown)}.", 422)
                    else:
                        cur.execute(f"drop table if exists {_q(table)}")
                        cur.execute(f"create table {_q(table)} ("
                                    + ", ".join(f"{_q(c)} {_pg_type(t)}" for c, t in staged.columns) + ")")
                    cols = ", ".join(_q(c) for c in names)
                    result = source.execute(f"select {cols} from incoming")
                    with cur.copy(f"COPY {_q(table)} ({cols}) FROM STDIN") as copy:
                        while batch := result.fetchmany(5000):
                            for row in batch:
                                copy.write_row(row)
            except psycopg.Error as error:
                raise ServiceError("The rows don't fit the table: "
                                   + (str(error).strip().splitlines() or [""])[0][:200], 422) from error
    finally:
        source.close()


def import_file(db: Session, user_id: int | None, source_id: int, *, data: bytes, filename: str, table: str,
                mode: str = "create", sheet: str | None = None) -> dict[str, Any]:
    from .data_sources import _load, refresh_schema

    record = _load(db, source_id)
    require(db, user_id, record.workspace_id, "build.data.manage")
    if record.mode != "provisioned":
        raise ServiceError("Files can be imported into Hephaestus stores only. Hephaestus never changes company "
                           "data in your own databases.", 422)
    _check_mode(mode)
    table = clean_identifier(table or os.path.splitext(filename or "")[0], set())
    staged = stage_file(data, filename, sheet)
    try:
        with _one_import_at_a_time(db, record):
            if record.kind == "duckdb":
                _into_duckdb(record, staged, table, mode)
            else:
                _into_postgres(record, staged, table, mode)
    finally:
        staged.close()
    refresh_schema(db, record)
    return {"table": table, "rows": staged.rows, "columns": [c for c, _ in staged.columns], "mode": mode}
