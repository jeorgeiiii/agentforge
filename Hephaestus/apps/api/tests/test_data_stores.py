"""Data stores (slice 2): stores Hephaestus provisions itself - PostgreSQL schemas and DuckDB files."""
import os

import pytest

from app.db import SessionLocal
from app.models import DataSourceRecord
from app.services.common import now_utc
from tests.test_api import _headers
from tests.test_data_sources import _owner_with_source, company_db  # noqa: F401  (fixture)


@pytest.fixture
def pg_admin_url():
    url = os.environ.get("TEST_PG_ADMIN_URL")
    if not url:
        pytest.skip("needs a PostgreSQL server: set TEST_PG_ADMIN_URL")
    return url


def test_deleted_store_is_not_found(client, company_db):  # noqa: F811
    owner, ws, source = _owner_with_source(client, "owner@deleted-store.test", company_db)
    with SessionLocal() as db:
        record = db.get(DataSourceRecord, source["id"])
        assert record.mode == "connected"
        record.deleted_at = now_utc()
        db.commit()
    assert client.get(f"/data-sources/{source['id']}/schema", headers=_headers(owner)).status_code == 404
    listed = client.get(f"/workspaces/{ws}/data-sources", headers=_headers(owner)).json()
    assert source["id"] not in [s["id"] for s in listed]


# ----------------------------------------------------------------- Task 2: provisioned PostgreSQL
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.services import data_sources, data_stores  # noqa: E402
from app.services.common import ServiceError  # noqa: E402
from app.services.credentials import decrypt_value  # noqa: E402
from tests.test_api import _signup  # noqa: E402


def _owner(client, email):
    token = _signup(client, email)
    ws = client.get("/workspaces", headers=_headers(token)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
    return uid, ws


def _write(record, *statements):
    engine = create_engine(decrypt_value(record.encrypted_write_url).replace("postgresql://", "postgresql+psycopg://"),
                           poolclass=NullPool)
    try:
        with engine.begin() as conn:
            for sql in statements:
                conn.execute(text(sql))
    finally:
        engine.dispose()


@pytest.fixture
def pg_stores(monkeypatch, pg_admin_url):
    monkeypatch.setattr(get_settings(), "data_stores_admin_url", pg_admin_url)
    return pg_admin_url


def test_provisioned_postgres_store_reads_its_own_tables(client, pg_stores):
    uid, ws = _owner(client, "owner@pg-store.test")
    with SessionLocal() as db:
        store = data_stores.provision_postgres(db, uid, ws, name="Front desk data", description="Intake")
        assert store.mode == "provisioned" and store.kind == "postgres" and store.store_ref.startswith("hs_")
        _write(store, "create table visits (id int, patient text)", "insert into visits values (1, 'Asha')")
        data_sources.refresh_schema(db, store)
        assert [t["name"] for t in store.schema_cache["tables"]] == ["visits"]  # only its own schema
        rows = data_sources.run_query(store, "select patient from visits")["rows"]
        assert rows == [{"patient": "Asha"}]
        shown = data_sources.source_to_dict(store)
        assert "heph_admin" not in str(shown) and "adminpw" not in str(shown)


def test_store_roles_cannot_reach_other_data(client, pg_stores):
    uid, ws = _owner(client, "owner@pg-isolation.test")
    with SessionLocal() as db:
        a = data_stores.provision_postgres(db, uid, ws, name="A")
        b = data_stores.provision_postgres(db, uid, ws, name="B")
        _write(b, "create table secrets (x text)", "insert into secrets values ('b-only')")
        _write(a, "create table mine (x text)")
        for sql in (f"select * from {b.store_ref}.secrets", "select * from public.alembic_version",
                    "select * from public.users"):
            with pytest.raises(ServiceError):
                data_sources.run_query(a, sql)
        with pytest.raises(ServiceError):
            data_sources.run_query(a, "with x as (select 1) select * from x; insert into mine values ('no')")
    engine = create_engine(decrypt_value(a.encrypted_url).replace("postgresql://", "postgresql+psycopg://"),
                           poolclass=NullPool)
    with engine.connect() as conn:  # even straight through the read login, writing is refused
        with pytest.raises(Exception):
            conn.execute(text("insert into mine values ('no')"))
    engine.dispose()


def test_without_admin_url_postgres_stores_are_off(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_stores_admin_url", "")
    uid, ws = _owner(client, "owner@pg-off.test")
    with SessionLocal() as db:
        with pytest.raises(ServiceError) as error:
            data_stores.provision_postgres(db, uid, ws, name="X")
    assert error.value.status_code == 409 and "not set up" in error.value.message


def test_only_owners_provision(client, pg_stores):
    owner_token = _signup(client, "owner@pg-roles.test")
    ws = client.get("/workspaces", headers=_headers(owner_token)).json()[0]["id"]
    editor = _signup(client, "editor@pg-roles.test")
    eid = client.get("/auth/me", headers=_headers(editor)).json()["id"]
    client.post(f"/workspaces/{ws}/members", json={"user_id": eid, "role": "editor"}, headers=_headers(owner_token))
    with SessionLocal() as db:
        with pytest.raises(ServiceError):
            data_stores.provision_postgres(db, eid, ws, name="X")


def _store_objects(admin_url):
    admin = create_engine(admin_url, poolclass=NullPool)
    with admin.connect() as conn:
        found = (conn.execute(text("select count(*) from pg_roles where rolname like 'hs\\_%'")).scalar(),
                 conn.execute(text("select count(*) from pg_namespace where nspname like 'hs\\_%'")).scalar())
    admin.dispose()
    return found


def test_failed_provisioning_leaves_nothing_behind(client, pg_stores, monkeypatch):
    uid, ws = _owner(client, "owner@pg-fail.test")

    def boom(*a, **k):
        raise RuntimeError("disk full")

    monkeypatch.setattr(data_stores, "_grant_default_privileges", boom)
    before = _store_objects(pg_stores)
    with SessionLocal() as db:
        records = db.query(DataSourceRecord).count()
        with pytest.raises(Exception):
            data_stores.provision_postgres(db, uid, ws, name="X")
        assert db.query(DataSourceRecord).count() == records
    assert _store_objects(pg_stores) == before


def test_dropping_a_store_with_tables_leaves_nothing(client, pg_stores):
    uid, ws = _owner(client, "owner@pg-drop.test")
    before = _store_objects(pg_stores)
    with SessionLocal() as db:
        store = data_stores.provision_postgres(db, uid, ws, name="Temp")
        _write(store, "create table t (x int)", "insert into t values (1)")
    data_stores.drop_postgres_store(store.store_ref)
    assert _store_objects(pg_stores) == before


# ----------------------------------------------------------------- Task 3: DuckDB stores
def _duck_with_table(client, email):
    uid, ws = _owner(client, email)
    with SessionLocal() as db:
        store = data_stores.provision_duckdb(db, uid, ws, name="Reports", description="Monthly figures")
        with data_stores.open_duckdb(store, write=True) as conn:
            conn.execute("create table claims (id integer, payer varchar, amount double)")
            conn.execute("insert into claims values (1, 'Medicare', 120.5), (2, 'Aetna', 80)")
        data_sources.refresh_schema(db, store)
        db.expunge(store)
    return store


def test_duckdb_store_reads_its_tables(client):
    store = _duck_with_table(client, "owner@duck-read.test")
    assert store.kind == "duckdb" and store.mode == "provisioned"
    assert [t["name"] for t in store.schema_cache["tables"]] == ["claims"]
    result = data_sources.run_query(store, "select payer, amount from claims order by id")
    assert result["rows"] == [{"payer": "Medicare", "amount": 120.5}, {"payer": "Aetna", "amount": 80.0}]
    assert data_sources.source_to_dict(store)["address"] == "Hephaestus store · DuckDB"


@pytest.fixture(scope="module")
def outside_files(tmp_path_factory):
    """Real files on the server, so only the lock (not a missing file) can stop a query from reading them."""
    import duckdb
    folder = tmp_path_factory.mktemp("outside")
    (folder / "secret.csv").write_text("secret\nserver-only\n")
    (folder / "secret.txt").write_text("server-only")
    duckdb.connect().execute(f"copy (select 'server-only' as secret) to '{folder / 'secret.parquet'}' (format parquet)")
    return folder


@pytest.mark.parametrize("sql", [
    "select * from read_csv('{f}/secret.csv')",
    "select content from read_text('{f}/secret.txt')",
    "select * from '{f}/secret.parquet'",
    "with x as (select 1) select * from read_parquet('{f}/secret.parquet')",
    "select * from glob('{f}/*')",
    "select * from 'https://example.com/x.csv'",
])
def test_duckdb_sql_cannot_reach_files_or_network(client, outside_files, sql):
    store = _duck_with_table(client, f"owner{abs(hash(sql))}@duck-files.test")
    with pytest.raises(ServiceError):
        data_sources.run_query(store, sql.format(f=outside_files))


def test_duckdb_configuration_cannot_be_changed_by_a_query(client):
    store = _duck_with_table(client, "owner@duck-config.test")
    with data_stores.open_duckdb(store, write=False) as conn:
        for sql in ("SET enable_external_access = true", "INSTALL httpfs", "ATTACH '/tmp/other.duckdb' AS o",
                    "COPY (select 1) TO '/tmp/out.csv'", "create table x (a int)"):
            with pytest.raises(Exception):
                conn.execute(sql)


# ----------------------------------------------------------------- Task 5: routes, delete, purge
import asyncio  # noqa: E402
from datetime import timedelta  # noqa: E402

from app.models import AuditEventRecord, MembershipRecord  # noqa: E402
from app.services import retention  # noqa: E402
from app.services.storage import get_storage  # noqa: E402

CSV = b"Payer,Amount\nMedicare,10\nAetna,5\n"


def _team(client, prefix):
    owner = _signup(client, f"{prefix}-owner@stores.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    people = {}
    for role in ("editor", "viewer"):
        token = _signup(client, f"{prefix}-{role}@stores.test")
        uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
        with SessionLocal() as db:
            db.add(MembershipRecord(workspace_id=ws, user_id=uid, role=role))
            db.commit()
        people[role] = token
    return ws, owner, people


def _create(client, token, ws, kind="duckdb", name="Reports"):
    return client.post(f"/workspaces/{ws}/data-stores", json={"kind": kind, "name": name}, headers=_headers(token))


def _upload(client, token, sid, data=CSV, name="claims.csv", **form):
    return client.post(f"/data-sources/{sid}/import", files={"file": (name, data, "text/csv")},
                       data={"table": "claims", "mode": "create", **form}, headers=_headers(token))


def test_create_and_import_through_the_api(client):
    ws, owner, _ = _team(client, "api-create")
    created = _create(client, owner, ws)
    assert created.status_code == 201, created.text
    store = created.json()
    assert store["mode"] == "provisioned" and store["kind"] == "duckdb" and store["address"] == "Hephaestus store · DuckDB"
    imported = _upload(client, owner, store["id"])
    assert imported.status_code == 200, imported.text
    assert imported.json()["rows"] == 2 and imported.json()["table"] == "claims"
    tried = client.post(f"/data-sources/{store['id']}/query", json={"sql": "select count(*) as n from claims"},
                        headers=_headers(owner))
    assert tried.status_code == 200 and tried.json()["rows"] == [{"n": 2}]
    with SessionLocal() as db:
        entry = db.query(AuditEventRecord).filter_by(workspace_id=ws, action="data_store.import").one()
        assert entry.details["rows"] == 2 and "Medicare" not in str(entry.details)
        assert db.query(AuditEventRecord).filter_by(workspace_id=ws, action="data_store.create").count() == 1


def test_only_owners_create_import_and_delete(client):
    ws, owner, people = _team(client, "api-roles")
    sid = _create(client, owner, ws).json()["id"]
    for role in ("editor", "viewer"):
        assert _create(client, people[role], ws).status_code == 403
        assert _upload(client, people[role], sid).status_code == 403
        assert client.request("DELETE", f"/data-sources/{sid}", json={"confirm_name": "Reports"},
                              headers=_headers(people[role])).status_code == 403


def test_unknown_kind_and_postgres_without_setup(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_stores_admin_url", "")
    ws, owner, _ = _team(client, "api-kinds")
    assert _create(client, owner, ws, kind="oracle").status_code == 422
    off = _create(client, owner, ws, kind="postgres")
    assert off.status_code == 409 and "not set up" in off.json()["detail"]
    caps = client.get("/data-stores/capabilities", headers=_headers(owner)).json()
    assert caps == {"postgres": False, "duckdb": True}


def test_upload_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_stores_max_upload_mb", 0)
    ws, owner, _ = _team(client, "api-limit")
    sid = _create(client, owner, ws).json()["id"]
    r = _upload(client, owner, sid)
    assert r.status_code == 413 and "MB" in r.json()["detail"]


def test_a_store_address_cannot_be_changed(client):
    ws, owner, _ = _team(client, "api-addr")
    sid = _create(client, owner, ws).json()["id"]
    for field in ("url", "write_url"):
        r = client.patch(f"/data-sources/{sid}", json={field: "postgresql://x:y@evil.example/db"}, headers=_headers(owner))
        assert r.status_code == 422, field
    assert client.patch(f"/data-sources/{sid}", json={"description": "Monthly"}, headers=_headers(owner)).status_code == 200


def test_delete_needs_the_name_then_purge_removes_the_file(client):
    ws, owner, _ = _team(client, "api-delete")
    sid = _create(client, owner, ws).json()["id"]
    _upload(client, owner, sid)
    wrong = client.request("DELETE", f"/data-sources/{sid}", json={"confirm_name": "reports?"}, headers=_headers(owner))
    assert wrong.status_code == 422 and "Reports" in wrong.json()["detail"]
    assert client.get(f"/data-sources/{sid}/schema", headers=_headers(owner)).status_code == 200
    ok = client.request("DELETE", f"/data-sources/{sid}", json={"confirm_name": " Reports "}, headers=_headers(owner))
    assert ok.status_code == 204
    assert client.get(f"/data-sources/{sid}/schema", headers=_headers(owner)).status_code == 404
    with SessionLocal() as db:
        key = db.get(DataSourceRecord, sid).store_ref
        asyncio.run(retention.run_retention(db))  # still inside the restore window: kept
        assert db.get(DataSourceRecord, sid) is not None
        assert b"".join(get_storage().get(key))
        later = now_utc() + timedelta(days=400)
        assert asyncio.run(retention.run_retention(db, now=later))["stores_purged"] >= 1
        db.expire_all()
        assert db.get(DataSourceRecord, sid) is None
    with pytest.raises(Exception):
        b"".join(get_storage().get(key))


def test_deleted_postgres_store_cannot_log_in_and_is_purged(client, pg_stores):
    ws, owner, _ = _team(client, "api-pgdel")
    created = _create(client, owner, ws, kind="postgres", name="Front desk")
    assert created.status_code == 201, created.text
    sid = created.json()["id"]
    with SessionLocal() as db:
        store = db.get(DataSourceRecord, sid)
        read_url, schema = decrypt_value(store.encrypted_url), store.store_ref
    before = _store_objects(pg_stores)
    assert client.request("DELETE", f"/data-sources/{sid}", json={"confirm_name": "Front desk"},
                          headers=_headers(owner)).status_code == 204
    engine = create_engine(read_url.replace("postgresql://", "postgresql+psycopg://"), poolclass=NullPool)
    with pytest.raises(Exception):
        with engine.connect() as conn:
            conn.execute(text("select 1"))
    engine.dispose()
    with SessionLocal() as db:
        assert asyncio.run(retention.run_retention(db, now=now_utc() + timedelta(days=400)))["stores_purged"] >= 1
    roles, schemas = _store_objects(pg_stores)
    assert (roles, schemas) == (before[0] - 2, before[1] - 1)
    assert schema


def test_workspace_purge_removes_its_stores(client):
    ws, owner, _ = _team(client, "api-wspurge")
    sid = _create(client, owner, ws).json()["id"]
    with SessionLocal() as db:
        key = db.get(DataSourceRecord, sid).store_ref
        asyncio.run(retention.purge_workspace(db, ws))
    with pytest.raises(Exception):
        b"".join(get_storage().get(key))


# ----------------------------------------------------------------- final review fixes
import threading  # noqa: E402

from app.services import store_import  # noqa: E402


def test_concurrent_imports_into_one_duckdb_store_keep_both_tables(client):
    uid, ws = _owner(client, "owner@duck-concurrent.test")
    with SessionLocal() as db:
        sid = data_stores.provision_duckdb(db, uid, ws, name="Reports").id
    errors = []

    def load(table):
        try:
            with SessionLocal() as db:
                store_import.import_file(db, uid, sid, data=CSV, filename=f"{table}.csv", table=table)
        except Exception as error:  # noqa: BLE001
            errors.append(error)

    threads = [threading.Thread(target=load, args=(t,)) for t in ("claims", "visits", "refunds")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    with SessionLocal() as db:
        store = db.get(DataSourceRecord, sid)
        assert sorted(t["name"] for t in data_stores.duckdb_schema(store)["tables"]) == ["claims", "refunds", "visits"]


def test_a_failing_store_purge_does_not_stop_retention(client, monkeypatch):
    ws, owner, _ = _team(client, "ret-fail")
    sid = _create(client, owner, ws).json()["id"]
    client.request("DELETE", f"/data-sources/{sid}", json={"confirm_name": "Reports"}, headers=_headers(owner))

    def broken(db, record):
        raise RuntimeError("storage is down")

    monkeypatch.setattr(data_stores, "purge_store", broken)
    with SessionLocal() as db:
        report = asyncio.run(retention.run_retention(db, now=now_utc() + timedelta(days=400)))
        assert "audit_entries_pruned" in report and "sessions_deleted" in str(report)
        record = db.get(DataSourceRecord, sid)
        assert record is not None and "storage is down" in (record.last_error or "")


def test_duckdb_queries_take_named_parameters(client):
    store = _duck_with_table(client, "owner@duck-params.test")
    rows = data_sources.run_query(store, "select id from claims where payer = :payer and amount > :min",
                                  {"payer": "Aetna", "min": 1})["rows"]
    assert rows == [{"id": 2}]
    text_rows = data_sources.run_query(store, "select ':payer' as literal, id from claims where payer = :payer",
                                       {"payer": "Aetna"})["rows"]
    assert text_rows == [{"literal": ":payer", "id": 2}]


def test_upload_over_the_limit_is_refused_before_it_is_read(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_stores_max_upload_mb", 1)
    ws, owner, _ = _team(client, "api-biglimit")
    sid = _create(client, owner, ws).json()["id"]
    body = b"x" * (3 * 1024 * 1024)
    r = client.post(f"/data-sources/{sid}/import", content=body,
                    headers={**_headers(owner), "Content-Type": "multipart/form-data; boundary=zzz"})
    assert r.status_code == 413


def test_store_roles_get_permission_denied_on_real_tables(client, pg_stores):
    admin = create_engine(pg_stores, poolclass=NullPool)
    with admin.begin() as conn:  # stand-ins for Hephaestus's own tables, in the same database as the stores
        conn.execute(text("create table if not exists public.users (email text)"))
        conn.execute(text("insert into public.users values ('owner@clinic.test')"))
    admin.dispose()
    uid, ws = _owner(client, "owner@pg-denied.test")
    with SessionLocal() as db:
        a = data_stores.provision_postgres(db, uid, ws, name="A")
        b = data_stores.provision_postgres(db, uid, ws, name="B")
        _write(b, "create table secrets (x text)", "insert into secrets values ('b-only')")
        for sql in (f"select * from {b.store_ref}.secrets", "select * from public.users"):
            with pytest.raises(ServiceError, match="permission denied"):
                data_sources.run_query(a, sql)
    for statement in (f"insert into {b.store_ref}.secrets values ('x')", "insert into public.users values ('x')",
                      f"create table {b.store_ref}.planted (x int)", "create table public.planted (x int)"):
        with pytest.raises(Exception, match="permission denied"):
            _write(a, statement)


def test_postgres_import_is_not_cut_off_by_the_query_timeout(client, pg_stores, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_source_query_timeout_seconds", 0.001)  # 1 ms for the store's roles
    uid, ws = _owner(client, "owner@pg-timeout.test")
    with SessionLocal() as db:
        sid = data_stores.provision_postgres(db, uid, ws, name="Slow").id
    rows = "".join(f"{i},Patient {i}\n" for i in range(20000)).encode()
    with SessionLocal() as db:
        result = store_import.import_file(db, uid, sid, data=b"id,name\n" + rows, filename="p.csv", table="p")
    assert result["rows"] == 20000
