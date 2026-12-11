# Data stores slice 2: provisioned PostgreSQL and DuckDB — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** owners create a PostgreSQL or DuckDB store from Hephaestus itself, load CSV, Excel or Parquet files into it, and agents and apps read it exactly like a connected database.

**Architecture:** provisioned stores are rows in the existing `data_sources` registry with `mode = "provisioned"`, so querying, masking, the data dictionary, audit, the Database block, app queries and the Update-records approval flow all keep working unchanged. A PostgreSQL store is a schema plus two least-privilege login roles (read, write) inside Hephaestus's own Postgres, reached through an admin connection; the read role's address is the store's `encrypted_url`, the write role's is `encrypted_write_url`. A DuckDB store is one file in the deployment's storage, opened read-only with outside file and network access switched off. Imports parse the file once (DuckDB for CSV and Parquet, openpyxl for Excel) and load it into either kind.

**Tech stack:** FastAPI, SQLAlchemy, psycopg 3, PostgreSQL 17, DuckDB 2.0, openpyxl; Next.js 15 web.

**Spec:** `docs/superpowers/specs/2026-11-15-data-stores-knowledge-ontology-design.md` (part 1, slice 2; decision 1: provision inside Hephaestus's own Postgres).

## Global constraints

- Provisioning, importing and deleting a store need `build.data.manage` (owners by default); reading stays `build.data.view`, writing SQL in apps `build.data.write`.
- Every store belongs to one workspace; a store's roles can read only their own schema.
- Store passwords are random (32 bytes, URL-safe), stored only inside the encrypted URLs, never sent to the browser or the worker.
- Identifiers Hephaestus creates are generated (`hs_store_<id>`, `hs_store_<id>_ro`, `hs_store_<id>_rw`); table and column names from files are cleaned to `[a-z_][a-z0-9_]{0,62}` and always quoted.
- Upload limit 50 MB per file; at most 1,000,000 rows and 300 columns per import.
- Deleting a store needs the store's name typed back; the store stops working at once, and its data is dropped by the retention job after the workspace's retention period (the spec's "kept until the retention job purges them").
- Provisioning PostgreSQL works only when `DATA_STORES_ADMIN_URL` is set (a role with CREATEROLE on Hephaestus's database); without it the option says so and stays off. DuckDB needs no setting.
- MySQL provisioning, HelixDB and the pgvector switch are not in this slice.
- `AUTH_REQUIRED` stays true in deployments; every new route joins the route-security sweep.

## Review focus

1. A store's SQL reading another store's schema, Hephaestus's own tables (`public.users`, `credentials`) or another database on the same server: must fail with a permission error.
2. DuckDB SQL reaching the server's files or network (`read_csv('/etc/passwd')`, `ATTACH`, `INSTALL httpfs`, `COPY ... TO`): must fail.
3. Hostile names in files (`"; drop table x; --"`, empty, duplicate, reserved words, 64+ characters, non-Latin): cleaned, de-duplicated, quoted.
4. Huge or malformed files (zip-bomb .xlsx, 2 GB CSV declared small, ragged rows, wrong encoding): refused with a clear message, store unchanged.
5. A deleted store: queries, imports and runs refuse at once; retention later drops schema and roles; a re-created store never reuses the old roles.

---

### Task 1: Store records, settings and the admin connection

**Files:** modify `apps/api/app/models.py`, `apps/api/app/config.py`; create `apps/api/app/migrations/versions/20261115_d2f6b9e3a5c1_data_stores.py`; modify `apps/api/app/services/data_sources.py` (`source_to_dict`, `_load`); create `apps/api/tests/test_data_stores.py`; modify `apps/api/tests/conftest.py`.

**Interfaces — produces:**
- `DataSourceRecord.mode: str` (`"connected"` default | `"provisioned"`), `.store_ref: str | None` (schema name or storage key), `.deleted_at: datetime | None`; `kind` gains `"duckdb"`.
- `Settings.data_stores_admin_url: str = ""`, `Settings.data_stores_max_upload_mb: int = 50`.
- `source_to_dict` adds `mode`, `deleted` (bool); `_load` raises NotFound for deleted stores.
- Test fixture `pg_admin_url` (from env `TEST_PG_ADMIN_URL`; tests that need it skip with a reason when unset).

- [ ] Test `test_deleted_store_is_not_found`: a connected sqlite source with `deleted_at` set → GET `/data-sources/{id}/schema` is 404 and it is missing from the workspace list.
- [ ] Run, expect FAIL (no column). Add columns, migration (batch alter, defaults `connected`), settings, `_load`/`list_sources` filters. Run, expect PASS. Full API suite green. Commit.

### Task 2: Provisioned PostgreSQL stores

**Files:** create `apps/api/app/services/data_stores.py`; test `apps/api/tests/test_data_stores.py`.

**Interfaces — produces:**
- `provision_postgres(db, user_id, workspace_id, *, name, description="") -> DataSourceRecord`
- `drop_postgres_store(admin_url: str, store_ref: str, store_id: int) -> None` (used by Task 5 purge)
- `_admin_engine() -> Engine` (raises `ServiceError(…, 409)` "PostgreSQL stores are not set up on this server" when the setting is empty).

Provisioning, in one admin transaction: `CREATE ROLE hs_store_<id>_ro LOGIN PASSWORD … NOINHERIT CONNECTION LIMIT 5`, same for `_rw`; `CREATE SCHEMA hs_store_<id> AUTHORIZATION <admin>`; `GRANT USAGE` on the schema to both; `GRANT CREATE` to `_rw`; `ALTER DEFAULT PRIVILEGES … GRANT SELECT ON TABLES TO _ro`, `… SELECT, INSERT, UPDATE, DELETE ON TABLES TO _rw`; `ALTER ROLE … SET search_path = hs_store_<id>` and `statement_timeout`. The record is inserted first (to get the id), then provisioning runs; on failure the record and any created objects are removed. Host check is skipped for provisioned stores (they live on Hephaestus's own server). URLs keep the admin URL's host, port and database.

- [ ] Tests (skip without `TEST_PG_ADMIN_URL`):
  - `test_provisioned_postgres_store_reads_its_own_tables`: provision, create a table through the write role, `run_query` via the read URL returns rows; `schema_cache` lists the table.
  - `test_store_roles_cannot_reach_other_data`: as store A's read role: `select * from hs_store_<B>.t` → permission error; `select * from public.users` → permission error; `insert` → read-only error.
  - `test_without_admin_url_postgres_stores_are_off`: 409 with the message above.
  - `test_failed_provisioning_leaves_nothing_behind`: force a failure after role creation (monkeypatch) → no record, no roles, no schema.
- [ ] RED, implement, GREEN, suite, commit.

### Task 3: DuckDB stores

**Files:** modify `apps/api/app/services/data_stores.py`, `apps/api/app/services/data_sources.py` (`_engine`/`_run_select`/`_read_schema` dispatch on `kind == "duckdb"`); test same file.

**Interfaces — produces:**
- `provision_duckdb(db, user_id, workspace_id, *, name, description="") -> DataSourceRecord` (empty database file stored at `ws-<ws>/stores/<id>.duckdb`)
- `open_duckdb(record, *, write: bool) -> ContextManager[duckdb.DuckDBPyConnection]`: copies the file to a local cache, opens it (`read_only=not write`), runs `SET enable_external_access = false; SET lock_configuration = true` before any user SQL, and on a write context uploads the file back.
- `run_query` and `refresh_schema` work for `kind == "duckdb"` with the same result shape, masking and row limits.

- [ ] Tests: `test_duckdb_store_reads_its_tables`; `test_duckdb_sql_cannot_reach_files_or_network` (each of `read_csv('/etc/passwd')`, `ATTACH '/tmp/x.db'`, `INSTALL httpfs`, `COPY (select 1) TO '/tmp/x.csv'`, `SET enable_external_access=true` → ServiceError); `test_duckdb_query_is_read_only` (`create table` refused).
- [ ] RED, implement, GREEN, suite, commit.

### Task 4: Importing files into a store

**Files:** create `apps/api/app/services/store_import.py`; test `apps/api/tests/test_store_import.py`.

**Interfaces — produces:**
- `read_table_file(data: bytes, filename: str) -> ParsedTable` (`columns: list[tuple[str, str]]` cleaned names with types `text|bigint|double precision|boolean|date|timestamp`, `rows` iterator, `row_count`); CSV and Parquet through DuckDB, `.xlsx` through openpyxl (first sheet, or `sheet` argument); refuses an `.xlsx` whose unpacked size passes 200 MB.
- `clean_identifier(name: str, taken: set[str]) -> str`.
- `import_file(db, user_id, source_id, *, data, filename, table, mode: "create"|"replace"|"append") -> dict` returning `{table, rows, columns}`; Postgres through the write role with `COPY`, DuckDB through `open_duckdb(write=True)`; one transaction, so a failed import changes nothing; refreshes `schema_cache`; audit `data.import` with table, rows and mode (no values).
- Connected (customer) databases refuse imports: "Hephaestus never changes company data."

- [ ] Tests: CSV with header types inferred; Excel first sheet; Parquet; hostile column names cleaned and unique; append with mismatched columns refused; replace swaps data; over-limit rows refused; failed import leaves the old table intact (Postgres and DuckDB); connected source refused.
- [ ] RED, implement, GREEN, suite, commit.

### Task 5: Routes, permissions, delete and purge

**Files:** modify `apps/api/app/routes/data_sources.py`, `apps/api/app/services/data_stores.py`, `apps/api/app/services/retention.py`, `apps/api/app/main.py` (retention loop already calls retention; add store purge), `apps/api/tests/test_route_security.py` (fixture gets a DuckDB store), test file.

**Interfaces — produces:**
- `POST /workspaces/{ws}/data-stores` `{kind: "postgres"|"duckdb", name, description}` → 201 store (manage).
- `POST /data-sources/{id}/import` multipart `file`, form `table`, `mode`, optional `sheet` → result (manage; rate-limited 10/min).
- `DELETE /data-sources/{id}` for a provisioned store needs body `{confirm_name}` equal to the name → soft delete: `deleted_at`, read and write roles `NOLOGIN` at once.
- `GET /data-stores/capabilities` → `{postgres: bool, duckdb: true}` (signed-in; listed in the sweep's own-scope list).
- `purge_deleted_stores(db, now) -> int` in retention: drops schema and roles, or the DuckDB file, for stores deleted longer than the workspace's retention period.

- [ ] Tests: viewer and editor get 403 on create, import, delete; wrong `confirm_name` → 422 and the store still works; after delete queries 404 and the roles cannot log in; purge drops schema and roles; outsider sweep passes with the new fixture.
- [ ] RED, implement, GREEN, suite, commit.

### Task 6: Company data page

**Files:** modify `apps/web/app/data/page.tsx`, `apps/web/lib/api.ts`, `apps/web/app/material.css`.

- "Add data" becomes a choice: **Connect your database** (existing form), **Create a PostgreSQL store** (shown disabled with the reason when the capability is off), **Create a DuckDB store** (for files and reports).
- Store rows show a "Hephaestus store" chip and the kind; their detail has **Import a file** (file, table name prefilled from the file name, Create / Replace / Add rows, sheet for Excel) and shows the result; Delete asks for the name.
- `tsc`, `next build`; Playwright tour against the API on the VM's real Postgres (`DATABASE_URL` and `DATA_STORES_ADMIN_URL` pointing at it): create both kinds, import a CSV and an Excel file, query from an app table block, delete with the name; 390 px; no console errors. Commit.

### Task 7: CI, local setup and docs

**Files:** modify `.github/workflows/ci.yml` (API job gets a `postgres:17` service and `TEST_PG_ADMIN_URL`), `infra/.env.example` and `infra/docker-compose.yml` (`DATA_STORES_ADMIN_URL` for local), `apps/api/pyproject.toml` (duckdb, openpyxl), `claude/next-steps.md` (project doc).

- [ ] CI file valid (`python -c "import yaml; yaml.safe_load(...)"`); full suites green with `TEST_PG_ADMIN_URL` set against the VM's Postgres; commit.
