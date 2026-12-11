"""Actions (ontology slice 3b): approved ways to change business objects, at once or after an approver's yes."""
import pytest

from app.db import SessionLocal
from app.models import AuditEventRecord, MembershipRecord, RecordChangeRecord, TaskRecord
from app.services import actions, data_sources, permissions
from app.services.common import ServiceError
from tests.test_api import _headers, _signup
from tests.test_data_stores import pg_admin_url, pg_stores  # noqa: F401
from tests.test_ontology import _publish, _referral_actions, _store_with_referrals


def test_action_permission_keys():
    assert permissions.role_has(None, "viewer", "apps.actions.run")
    assert not permissions.role_has(None, "editor", "apps.actions.approve")
    assert permissions.role_has(None, "owner", "apps.actions.approve")


@pytest.fixture
def referrals(client, request):
    owner, ws, sid = _store_with_referrals(client, f"act{abs(hash(request.node.name)) % 10**8}")
    _publish(client, owner, ws, lambda d: _referral_actions(d, sid))
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    return owner, uid, ws, sid


def _person(client, ws, role, email):
    token = _signup(client, email)
    uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
    with SessionLocal() as db:
        db.add(MembershipRecord(workspace_id=ws, user_id=uid, role=role))
        db.commit()
    return token, uid


def _rows(sid):
    with SessionLocal() as db:
        return data_sources.run_query(db.get(data_sources.DataSourceRecord, sid),
                                      "select ref_id, mrn, status, note from refs order by ref_id", unmasked=True)["rows"]


def _run(uid, ws, action, key=None, inputs=None):
    with SessionLocal() as db:
        return actions.run(db, uid, ws, "referral", action, key, inputs or {})


def test_an_action_without_approval_runs_at_once(client, referrals):
    _, uid, ws, sid = referrals
    result = _run(uid, ws, "add_note", 1, {"note": "Called the patient"})
    assert result["status"] == "applied"
    assert _rows(sid)[0]["note"] == "Called the patient"
    with SessionLocal() as db:
        change = db.query(RecordChangeRecord).filter_by(workspace_id=ws).one()
        assert change.before == {"note": None} and change.after == {"note": "Called the patient"} and change.run_id is None
        assert db.query(AuditEventRecord).filter_by(workspace_id=ws, action="action.run").count() == 1


def test_create_action(client, referrals):
    _, uid, ws, sid = referrals
    assert _run(uid, ws, "new_referral", None, {"id": 3, "patient": "P-9"})["status"] == "pending"
    assert len(_rows(sid)) == 2  # it needs approval (the default)


def test_approval_flow(client, referrals):
    owner, uid, ws, sid = referrals
    viewer, viewer_id = _person(client, ws, "viewer", f"front{ws}@act.test")
    pending = _run(viewer_id, ws, "close", 2)
    assert pending["status"] == "pending" and pending["preview"]["changes"][0]["after"] == {"status": "closed"}
    assert _rows(sid)[1]["status"] == "open"
    rid = pending["request_id"]
    with SessionLocal() as db:
        task = db.query(TaskRecord).filter_by(workspace_id=ws).one()
        assert "Close referral" in task.title and task.data["action_request_id"] == rid
    assert client.post(f"/action-requests/{rid}/approve", headers=_headers(viewer)).status_code == 403
    listed = client.get(f"/workspaces/{ws}/action-requests?status=pending", headers=_headers(owner)).json()
    assert [r["id"] for r in listed] == [rid]
    assert "check" not in listed[0]["preview"] and listed[0]["preview"]["changes"][0]["after"] == {"status": "closed"}
    approved = client.post(f"/action-requests/{rid}/approve", headers=_headers(owner))
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "applied" and _rows(sid)[1]["status"] == "closed"
    with SessionLocal() as db:
        assert db.query(TaskRecord).filter_by(workspace_id=ws).one().status == "done"
    again = client.post(f"/action-requests/{rid}/approve", headers=_headers(owner))
    assert again.status_code == 409
    with SessionLocal() as db:
        assert db.query(RecordChangeRecord).filter_by(workspace_id=ws).count() == 1  # written once


def test_reject_changes_nothing(client, referrals):
    owner, uid, ws, sid = referrals
    rid = _run(uid, ws, "close", 1)["request_id"]
    r = client.post(f"/action-requests/{rid}/reject", json={"reason": "Not yet"}, headers=_headers(owner))
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert _rows(sid)[0]["status"] == "open"
    with SessionLocal() as db:
        assert db.query(TaskRecord).filter_by(workspace_id=ws).one().status == "cancelled"


def test_a_record_changed_since_the_preview_is_not_overwritten(client, referrals):
    owner, uid, ws, sid = referrals
    rid = _run(uid, ws, "close", 1)["request_id"]
    _run(uid, ws, "add_note", 1, {"note": "x"})  # unrelated column: fine
    from app.services import data_stores
    with SessionLocal() as db:
        with data_stores.open_duckdb(db.get(data_sources.DataSourceRecord, sid), write=True) as conn:
            conn.execute("update refs set status = 'on hold' where ref_id = 1")
    r = client.post(f"/action-requests/{rid}/approve", headers=_headers(owner))
    assert r.status_code == 409 and "changed" in r.json()["detail"]
    assert _rows(sid)[0]["status"] == "on hold"


@pytest.mark.parametrize("action, key, inputs, message", [
    ("add_note", 1, {}, "note"),                                    # required input missing
    ("add_note", 1, {"note": "x", "status": "closed"}, "status"),   # not one of the action's inputs
    ("add_note", 99, {"note": "x"}, "99"),                          # no such record
    ("add_note", None, {"note": "x"}, "key"),                       # update needs a key
    ("close", 1, {"status": "reopened"}, "status"),                 # fixed values can't be overridden
    ("nope", 1, {}, "nope"),
    ("add_note", 1, {"note": "x" * 5000}, "4000"),
])
def test_bad_runs_are_refused(client, referrals, action, key, inputs, message):
    _, uid, ws, sid = referrals
    with pytest.raises(ServiceError, match=message):
        _run(uid, ws, action, key, inputs)
    assert _rows(sid)[0]["note"] is None


def test_outsiders_and_people_without_the_key(client, referrals):
    owner, uid, ws, sid = referrals
    outsider = _signup(client, f"out{ws}@act.test")
    oid = client.get("/auth/me", headers=_headers(outsider)).json()["id"]
    with pytest.raises(ServiceError):
        _run(oid, ws, "add_note", 1, {"note": "x"})
    rid = _run(uid, ws, "close", 1)["request_id"]
    assert client.post(f"/action-requests/{rid}/approve", headers=_headers(outsider)).status_code in (403, 404)
    assert client.get(f"/workspaces/{ws}/action-requests", headers=_headers(outsider)).status_code in (403, 404)


def test_actions_on_a_postgres_store(client, pg_stores):  # noqa: F811
    from app.services import data_stores, store_import
    from tests.test_ontology import _get, _save
    owner = _signup(client, "pg@act.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    uid = client.get("/auth/me", headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        store = data_stores.provision_postgres(db, uid, ws, name="FD")
        store_import.import_file(db, uid, store.id, filename="r.csv", table="refs",
                                 data=b"ref_id,mrn,status,note\n1,P-1,open,x\n")
        sid = store.id
    _publish(client, owner, ws, lambda d: _referral_actions(d, sid, approval=False))
    assert _run(uid, ws, "close", 1)["status"] == "applied"
    assert _rows(sid)[0]["status"] == "closed"


# --- final review fixes ---------------------------------------------------------------------------------------

def test_approval_writes_only_what_the_approver_saw(client, referrals):
    owner, uid, ws, sid = referrals
    rid = _run(uid, ws, "close", 1)["request_id"]  # shown: status open -> closed

    def void(draft):
        draft = _referral_actions(draft, sid)
        draft["types"]["referral"]["actions"][0]["set"] = {"status": "void", "note": "voided"}
        return draft
    _publish(client, owner, ws, void)
    r = client.post(f"/action-requests/{rid}/approve", headers=_headers(owner))
    assert r.status_code == 409, r.text
    assert _rows(sid)[0]["status"] == "open" and _rows(sid)[0]["note"] is None


def test_create_approval_writes_only_what_the_approver_saw(client, referrals):
    owner, uid, ws, sid = referrals
    rid = _run(uid, ws, "new_referral", None, {"id": 3, "patient": "P-9"})["request_id"]

    def changed(draft):
        draft = _referral_actions(draft, sid)
        draft["types"]["referral"]["actions"][2]["set"] = {"status": "closed"}
        return draft
    _publish(client, owner, ws, changed)
    assert client.post(f"/action-requests/{rid}/approve", headers=_headers(owner)).status_code == 409
    assert len(_rows(sid)) == 2


def test_actions_keep_to_the_mappings_row_filter(client, referrals):
    owner, uid, ws, sid = referrals

    def only_first(draft):
        draft = _referral_actions(draft, sid)
        draft["types"]["referral"]["mappings"][0]["where"] = "ref_id = 1"
        return draft
    _publish(client, owner, ws, only_first)
    with pytest.raises(ServiceError, match="2"):
        _run(uid, ws, "add_note", 2, {"note": "outside"})
    assert _rows(sid)[1]["note"] is None
    assert _run(uid, ws, "add_note", 1, {"note": "inside"})["status"] == "applied"


def test_requests_never_show_masked_inputs_or_keys(client, referrals):
    owner, uid, ws, sid = referrals

    def masked(draft):
        draft = _referral_actions(draft, sid)
        draft["types"]["referral"]["properties"]["note"]["mask"] = "hide"
        draft["types"]["referral"]["properties"]["id"]["mask"] = "hide"
        draft["types"]["referral"]["actions"][1]["approval"] = True
        return draft
    _publish(client, owner, ws, masked)
    pending = _run(uid, ws, "add_note", 2, {"note": "Patient has HIV"})
    rid = pending["request_id"]
    shown = client.get(f"/action-requests/{rid}", headers=_headers(owner))
    assert shown.status_code == 200 and "HIV" not in shown.text and shown.json()["key"] != "2"
    listed = client.get(f"/workspaces/{ws}/action-requests", headers=_headers(owner)).text
    assert "HIV" not in listed
    with SessionLocal() as db:
        task = db.query(TaskRecord).filter_by(workspace_id=ws).one()
        assert not task.title.endswith(" 2")
        details = [e.details for e in db.query(AuditEventRecord).filter_by(workspace_id=ws, action="action.request")]
        assert details and all(d.get("key") in (None, "") or d["key"] != 2 for d in details)
    approved = client.post(f"/action-requests/{rid}/approve", headers=_headers(owner))
    assert approved.status_code == 200, approved.text
    assert "HIV" not in approved.text and _rows(sid)[1]["note"] == "Patient has HIV"


def test_a_second_decision_while_one_is_being_applied_is_refused(client, referrals, monkeypatch):
    from app.services import data_writes
    owner, uid, ws, sid = referrals
    rid = _run(uid, ws, "close", 1)["request_id"]
    real, seen = data_writes.write_changes, []

    def racing(*args, **kwargs):
        if not seen:
            seen.append("racing")
            for decide in (lambda db: actions.approve(db, uid, rid), lambda db: actions.reject(db, uid, rid, "no")):
                with SessionLocal() as other:
                    try:
                        decide(other)
                        seen.append("ok")
                    except ServiceError as error:
                        seen.append(error.status_code)
        return real(*args, **kwargs)
    monkeypatch.setattr(data_writes, "write_changes", racing)
    with SessionLocal() as db:
        assert actions.approve(db, uid, rid)["status"] == "applied"
    assert seen == ["racing", 409, 409]
    assert _rows(sid)[0]["status"] == "closed"
    with SessionLocal() as db:
        from app.models import ActionRequestRecord
        assert db.get(ActionRequestRecord, rid).status == "applied"
