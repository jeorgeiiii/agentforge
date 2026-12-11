"""Importing CSV, Excel and Parquet files into a store Hephaestus provisioned (data stores, slice 2)."""
import io
import zipfile

import openpyxl
import pytest

from app.db import SessionLocal
from app.services import data_sources, data_stores, store_import
from app.services.common import ServiceError
from tests.test_data_sources import _owner_with_source, company_db  # noqa: F401
from tests.test_data_stores import _owner, pg_admin_url, pg_stores  # noqa: F401

CSV = b"Patient Name,Visits,Balance,First Visit\nAsha,3,120.5,2026-01-04\nRavi,1,0,2026-02-11\n"


def _duck(client, email):
    uid, ws = _owner(client, email)
    with SessionLocal() as db:
        store = data_stores.provision_duckdb(db, uid, ws, name="Reports")
        return uid, store.id


def _import(uid, store_id, data, filename, table="patients", mode="create", **extra):
    with SessionLocal() as db:
        return store_import.import_file(db, uid, store_id, data=data, filename=filename, table=table, mode=mode, **extra)


def _query(store_id, sql):
    with SessionLocal() as db:
        return data_sources.run_query(db.get(data_sources.DataSourceRecord, store_id), sql)["rows"]


def _xlsx(sheets):
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_clean_identifier():
    taken: set[str] = set()
    names = [store_import.clean_identifier(n, taken) for n in
             ["Patient Name", "patient name", "1st visit", '"; drop table x; --', "", "select", "Ünïcode Ñame",
              "x" * 80]]
    assert names[:3] == ["patient_name", "patient_name_2", "c_1st_visit"]
    assert names[3] == "drop_table_x" and names[4] == "column" and names[5] == "select"
    assert names[6] == "unicode_name" and len(names[7]) == 63
    assert len(set(names)) == len(names)


def test_csv_into_duckdb_with_types(client):
    uid, sid = _duck(client, "owner@imp-csv.test")
    result = _import(uid, sid, CSV, "patients.csv")
    assert result == {"table": "patients", "rows": 2,
                      "columns": ["patient_name", "visits", "balance", "first_visit"], "mode": "create"}
    assert _query(sid, "select patient_name, visits, balance, first_visit from patients order by visits") == [
        {"patient_name": "Ravi", "visits": 1, "balance": 0.0, "first_visit": "2026-02-11"},
        {"patient_name": "Asha", "visits": 3, "balance": 120.5, "first_visit": "2026-01-04"}]
    with SessionLocal() as db:
        assert [t["name"] for t in db.get(data_sources.DataSourceRecord, sid).schema_cache["tables"]] == ["patients"]


def test_excel_first_sheet_or_named_sheet(client):
    uid, sid = _duck(client, "owner@imp-xlsx.test")
    book = _xlsx({"Jan": [["Payer", "Amount"], ["Medicare", 10], ["Aetna", 5]], "Feb": [["Payer", "Amount"], ["BCBS", 7]]})
    assert _import(uid, sid, book, "claims.xlsx", table="claims")["rows"] == 2
    assert _import(uid, sid, book, "claims.xlsx", table="feb", sheet="Feb")["rows"] == 1
    assert _query(sid, "select payer, amount from feb") == [{"payer": "BCBS", "amount": 7}]
    with pytest.raises(ServiceError, match="sheet"):
        _import(uid, sid, book, "claims.xlsx", table="x", sheet="Mar")


def test_parquet_into_duckdb(client, tmp_path):
    import duckdb
    path = tmp_path / "f.parquet"
    duckdb.connect().execute(f"copy (select 1 as id, 'a' as name) to '{path}' (format parquet)")
    uid, sid = _duck(client, "owner@imp-parquet.test")
    assert _import(uid, sid, path.read_bytes(), "f.parquet", table="f")["rows"] == 1


def test_append_and_replace(client):
    uid, sid = _duck(client, "owner@imp-modes.test")
    _import(uid, sid, CSV, "p.csv")
    with pytest.raises(ServiceError, match="already exists"):
        _import(uid, sid, CSV, "p.csv")
    assert _import(uid, sid, b"Patient Name,Visits\nMeera,2\n", "more.csv", mode="append")["rows"] == 1
    assert len(_query(sid, "select * from patients")) == 3
    with pytest.raises(ServiceError, match="not in the table"):
        _import(uid, sid, b"Unknown Column\nx\n", "bad.csv", mode="append")
    _import(uid, sid, b"Patient Name\nOnly\n", "new.csv", mode="replace")
    assert _query(sid, "select * from patients") == [{"patient_name": "Only"}]


def test_failed_import_leaves_the_old_table(client):
    uid, sid = _duck(client, "owner@imp-fail.test")
    _import(uid, sid, CSV, "p.csv")
    with pytest.raises(ServiceError):
        _import(uid, sid, b"Visits\nnot-a-number\n", "bad.csv", mode="append")
    assert len(_query(sid, "select * from patients")) == 2


def test_limits_and_bad_files(client, monkeypatch):
    uid, sid = _duck(client, "owner@imp-limits.test")
    monkeypatch.setattr(store_import, "MAX_ROWS", 1)
    with pytest.raises(ServiceError, match="rows"):
        _import(uid, sid, CSV, "p.csv")
    with pytest.raises(ServiceError, match="CSV, Excel"):
        _import(uid, sid, b"x", "notes.docx")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", "<a>" + "a" * 220_000_000 + "</a>")
    with pytest.raises(ServiceError, match="too large"):
        _import(uid, sid, buf.getvalue(), "bomb.xlsx")


def test_connected_databases_refuse_imports(client, company_db):  # noqa: F811
    owner, ws, source = _owner_with_source(client, "owner@imp-connected.test", company_db)
    with SessionLocal() as db:
        uid = db.query(data_sources.DataSourceRecord).get(source["id"]).created_by
    with pytest.raises(ServiceError, match="never changes company data"):
        _import(uid, source["id"], CSV, "p.csv")


def test_editors_cannot_import(client):
    from tests.test_api import _headers, _signup
    uid, sid = _duck(client, "owner@imp-editor.test")
    with SessionLocal() as db:
        ws = db.get(data_sources.DataSourceRecord, sid).workspace_id
    editor = _signup(client, "editor@imp-editor.test")
    eid = client.get("/auth/me", headers=_headers(editor)).json()["id"]
    from app.models import MembershipRecord
    with SessionLocal() as db:
        db.add(MembershipRecord(workspace_id=ws, user_id=eid, role="editor"))
        db.commit()
    with pytest.raises(ServiceError):
        _import(eid, sid, CSV, "p.csv")


def test_csv_into_postgres_and_failed_import_is_rolled_back(client, pg_stores):  # noqa: F811
    uid, ws = _owner(client, "owner@imp-pg.test")
    with SessionLocal() as db:
        store = data_stores.provision_postgres(db, uid, ws, name="Front desk")
        sid = store.id
    assert _import(uid, sid, CSV, "patients.csv")["rows"] == 2
    assert _query(sid, "select patient_name, visits from patients order by visits") == [
        {"patient_name": "Ravi", "visits": 1}, {"patient_name": "Asha", "visits": 3}]
    with pytest.raises(ServiceError):
        _import(uid, sid, b"Visits\nnot-a-number\n", "bad.csv", mode="append")
    assert len(_query(sid, "select * from patients")) == 2
    _import(uid, sid, b"Patient Name\nOnly\n", "new.csv", mode="replace")
    assert _query(sid, "select * from patients") == [{"patient_name": "Only"}]


def test_identifiers_keep_leading_zeros(client):
    uid, sid = _duck(client, "owner@imp-zeros.test")
    _import(uid, sid, b"MRN,Zip,Visits\n00123,02134,3\n45,99999,1\n", "ids.csv", table="ids")
    assert _query(sid, "select mrn, zip, visits from ids order by visits") == [
        {"mrn": "45", "zip": "99999", "visits": 1}, {"mrn": "00123", "zip": "02134", "visits": 3}]
    book = _xlsx({"S": [["MRN", "Visits"], ["00777", 2]]})
    _import(uid, sid, book, "x.xlsx", table="xl")
    assert _query(sid, "select mrn from xl") == [{"mrn": "00777"}]


def test_a_parquet_row_bomb_is_refused(client, tmp_path, monkeypatch):
    import duckdb
    monkeypatch.setattr(store_import, "MAX_ROWS", 1000)
    path = tmp_path / "bomb.parquet"
    duckdb.connect().execute(f"copy (select 1 as x from range(500000)) to '{path}' (format parquet)")
    uid, sid = _duck(client, "owner@imp-pqbomb.test")
    with pytest.raises(ServiceError, match="rows"):
        _import(uid, sid, path.read_bytes(), "bomb.parquet", table="b")


def test_a_far_away_excel_cell_is_refused(client):
    book = openpyxl.Workbook()
    book.active["A1"] = "Name"
    book.active.cell(row=1, column=400, value="far")
    out = io.BytesIO()
    book.save(out)
    uid, sid = _duck(client, "owner@imp-wide.test")
    with pytest.raises(ServiceError, match="columns"):
        _import(uid, sid, out.getvalue(), "wide.xlsx", table="w")
