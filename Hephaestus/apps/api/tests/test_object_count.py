"""The objects 'count' request (App builder slice 3, task 4): counts by property or per day/week/month."""
import datetime as dt
import uuid

import pytest

from app.db import SessionLocal
from app.services import objects
from app.services.common import ServiceError
from tests.test_api import _headers, _signup
from tests.test_graph_sync import _store, publish

TODAY = dt.datetime.now(dt.timezone.utc).date()
MONDAY = TODAY - dt.timedelta(days=TODAY.weekday())


def _rows():
    lines = ["ref_id,status,sent_on,patient,department"]
    n = 0
    # this week: 6 open; last week: 3 closed; 5 weeks ago: 7 open; 10 weeks ago: 2 closed
    for weeks, count, status in ((0, 6, "open"), (1, 3, "closed"), (5, 7, "open"), (10, 2, "closed")):
        for _ in range(count):
            n += 1
            day = MONDAY - dt.timedelta(weeks=weeks)
            lines.append(f"R-{n},{status},{day.isoformat()},Patient {n},{'Cardio' if n % 2 else 'Eye'}")
    return ("\n".join(lines) + "\n").encode()


def _definition(sid, **extra):
    referral = {"key": "id", "properties": {
        "id": {"type": "id"}, "status": {"type": "text"}, "sent_on": {"type": "date"},
        "patient": {"type": "text", "mask": "initials"}, "department": {"type": "text"},
        "upper_dept": {"type": "text"}, "patient_tag": {"type": "text"}, "status_text": {"type": "text"}},
        "mappings": [{"data_source_id": sid, "table": "refs", "columns": {
            "id": "ref_id", "status": "status", "sent_on": "sent_on", "patient": "patient", "department": "department",
            "upper_dept": "UPPER(department)", "patient_tag": "patient || '-x'", "status_text": "status"}, **extra}]}
    return {"types": {"referral": referral}, "links": []}


@pytest.fixture
def counted(client):
    owner = _signup(client, f"c{uuid.uuid4().hex[:10]}@count.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        sid = _store(db, uid, ws, "Front desk", {"refs": _rows()})
    publish(client, owner, ws, _definition(sid))
    return owner, ws, sid


def _count(ws, **request):
    with SessionLocal() as db:
        return objects.run_request(db, ws, {"action": "count", "type": "referral", **request}, ["referral"])


def test_count_by_property(counted):
    _, ws, _ = counted
    groups = _count(ws, group_by="status")["groups"]
    assert groups == [{"key": "open", "count": 13}, {"key": "closed", "count": 5}]  # biggest first


def test_count_by_week_and_month(counted):
    _, ws, _ = counted
    weeks = _count(ws, group_by="sent_on", bucket="week")["groups"]
    assert [g["key"] for g in weeks] == sorted(g["key"] for g in weeks)  # oldest first
    assert weeks[-1] == {"key": MONDAY.isoformat(), "count": 6}
    assert all(dt.date.fromisoformat(g["key"]).weekday() == 0 for g in weeks)  # weeks start on Monday
    months = _count(ws, group_by="sent_on", bucket="month")["groups"]
    assert all(g["key"].endswith("-01") for g in months) and sum(g["count"] or 0 for g in months) >= 13


def test_count_last_n_buckets(counted):
    _, ws, _ = counted
    weeks = _count(ws, group_by="sent_on", bucket="week", last=2)["groups"]
    assert [g.get("count") for g in weeks] == [None, 6] and weeks[0]["small"] is True  # 3 is shown as "<5"


def test_count_keeps_newest_when_over_limit(counted):
    _, ws, _ = counted
    result = _count(ws, group_by="sent_on", bucket="week", limit=2)
    assert [g["key"] for g in result["groups"]] == [(MONDAY - dt.timedelta(weeks=1)).isoformat(), MONDAY.isoformat()]
    assert result["truncated"] is True


def test_count_hides_small_groups(counted):
    _, ws, _ = counted
    groups = {g["key"]: g for g in _count(ws, group_by="sent_on", bucket="week")["groups"]}
    assert groups[(MONDAY - dt.timedelta(weeks=1)).isoformat()] == {
        "key": (MONDAY - dt.timedelta(weeks=1)).isoformat(), "count": None, "small": True}


def test_count_refuses_masked_group_by(counted):
    _, ws, _ = counted
    with pytest.raises(ServiceError) as error:
        _count(ws, group_by="patient")
    assert error.value.status_code == 422 and error.value.message == "'patient' of 'referral' is masked: it can't be grouped on."


def test_count_filters_follow_the_masked_rule(counted):
    _, ws, _ = counted
    with pytest.raises(ServiceError, match="masked"):
        _count(ws, group_by="status", filters=[{"property": "patient", "op": "contains", "value": "Pat"}])
    assert _count(ws, group_by="status", filters=[{"property": "patient", "op": "=", "value": "Patient 1"}])["groups"] == [
        {"key": "open", "count": None, "small": True}]


def test_count_respects_row_filter(client, counted):
    owner, ws, sid = counted
    publish(client, owner, ws, _definition(sid, where="status = 'open'"))
    assert [g["key"] for g in _count(ws, group_by="status")["groups"]] == ["open"]


def test_count_on_an_expression_property(counted):
    _, ws, _ = counted
    assert {g["key"] for g in _count(ws, group_by="upper_dept")["groups"]} == {"CARDIO", "EYE"}
    with pytest.raises(ServiceError, match="masked"):  # mentions the masked column: hidden, so it can't be grouped
        _count(ws, group_by="patient_tag")


def test_count_bucket_on_text_dates(counted):
    _, ws, _ = counted  # sent_on arrived as text from the CSV in some stores: works or a clear 422, never 500
    try:
        groups = _count(ws, group_by="sent_on", bucket="day")["groups"]
        assert sum(g["count"] or 0 for g in groups) <= 18
    except ServiceError as error:
        assert error.status_code == 422


def test_count_bucket_only_on_dates(counted):
    _, ws, _ = counted
    with pytest.raises(ServiceError, match="date"):
        _count(ws, group_by="status", bucket="week")


@pytest.mark.parametrize("request_", [
    {"group_by": "nope"}, {"group_by": "status", "bucket": "year"}, {"group_by": "status", "limit": 0},
    {"group_by": "status", "limit": 101}, {"group_by": "sent_on", "bucket": "week", "last": 0}, {},
])
def test_bad_counts(counted, request_):
    _, ws, _ = counted
    with pytest.raises(ServiceError) as error:
        _count(ws, **request_)
    assert error.value.status_code == 422


from tests.test_data_stores import pg_admin_url, pg_stores  # noqa: E402,F401


def test_count_by_week_on_postgres(client, pg_stores):  # noqa: F811
    from app.services import data_stores, store_import
    owner = _signup(client, f"pg{uuid.uuid4().hex[:8]}@count.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        store = data_stores.provision_postgres(db, uid, ws, name="FD")
        store_import.import_file(db, uid, store.id, filename="r.csv", table="refs", data=_rows())
        sid = store.id
    publish(client, owner, ws, _definition(sid))
    weeks = _count(ws, group_by="sent_on", bucket="week", last=2)["groups"]
    assert weeks[-1] == {"key": MONDAY.isoformat(), "count": 6} and len(weeks) == 2
    assert _count(ws, group_by="status")["groups"][0] == {"key": "open", "count": 13}


def test_small_groups_are_sorted_by_name_not_by_count(client):
    owner = _signup(client, f"s{uuid.uuid4().hex[:10]}@count.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    lines = ["ref_id,status,sent_on,patient,department"]
    n = 0
    for dept, count in (("Zeta", 4), ("Yak", 3), ("Xen", 2), ("Wolf", 1), ("Alpha", 9)):
        for _ in range(count):
            n += 1
            lines.append(f"R-{n},open,{MONDAY.isoformat()},P{n},{dept}")
    with SessionLocal() as db:
        sid = _store(db, uid, ws, "FD", {"refs": ("\n".join(lines) + "\n").encode()})
    publish(client, owner, ws, _definition(sid))
    groups = _count(ws, group_by="department")["groups"]
    assert groups[0] == {"key": "Alpha", "count": 9}
    assert [g["key"] for g in groups[1:]] == ["Wolf", "Xen", "Yak", "Zeta"]  # small groups give nothing away by order
