"""setup.py / reset.py against an in-process API: idempotent, never prints the key, reset restores the seed."""

from datetime import date

from demo.medical_office import reset, setup
from demo.tests.api_env import new_ip, owner_api

TODAY = date(2026, 11, 17)
KEY = "sk-ant-DO-NOT-PRINT-0123456789"


def _run(api, ws, tmp_path):
    return setup.run_setup(api, ws, model={"name": "Claude (demo)", "api_key": KEY,
                                           "base_url": "https://api.anthropic.com/v1", "model": "claude-x"},
                           fhir={"base_url": "http://127.0.0.1:8090/fhir", "token": "read-secret"},
                           out_dir=tmp_path, today=TODAY)


def test_setup_twice_creates_nothing_twice(tmp_path):
    api, ws = owner_api("setup-twice@demo.test")
    first = _run(api, ws, tmp_path)
    api.extra_headers["X-Forwarded-For"] = new_ip()
    second = _run(api, ws, tmp_path)
    assert first == second
    sources = api.call("GET", f"/workspaces/{ws}/data-sources")
    assert [s["name"] for s in sources] == [setup.STORE_NAME]
    names = [c["name"] for c in api.call("GET", f"/credentials?workspace_id={ws}")]
    assert sorted(names) == sorted(set(names)) and {"Claude (demo)", "Synthetic EHR (FHIR)"} <= set(names)
    store = sources[0]
    assert store["table_count"] == 9
    assert store["dictionary"]["writable"]["messages"]["approval"] is False
    onto = api.call("GET", f"/workspaces/{ws}/ontology")
    assert {"patient", "lab_followup", "referral"} <= set(onto["published"]["types"])
    rows = api.call("POST", f"/data-sources/{store['id']}/query",
                    {"sql": "select count(*) as n from patients"})["rows"]
    assert rows[0]["n"] == 12


def test_setup_never_prints_the_key(tmp_path, capsys):
    api, ws = owner_api("setup-key@demo.test")
    _run(api, ws, tmp_path)
    out = capsys.readouterr()
    assert KEY not in out.out and KEY not in out.err and "read-secret" not in out.out


def test_reset_restores_seed_state(tmp_path):
    api, ws = owner_api("setup-reset@demo.test")
    ids = _run(api, ws, tmp_path)
    store = ids["store_id"]
    api.call("POST", f"/workspaces/{ws}/tasks", {"title": "Rehearsal leftover", "priority": "urgent"})
    from app.db import SessionLocal
    from app.services import actions

    uid = api.call("GET", "/auth/me")["id"]
    with SessionLocal() as db:  # a rehearsal changed a referral and left a booking waiting for approval
        referral = actions.run(db, uid, ws, "referral", "log_follow_up", "R-001", {"last_contact_on": "2026-11-17"})
        assert referral["status"] == "applied"
        booking = actions.run(db, uid, ws, "appointment", "book_appointment", None,
                              {"appointment_id": "A-099", "patient_id": "P001", "starts_at": "2026-11-18T10:00",
                               "ends_at": "2026-11-18T10:30", "reason": "Potassium recheck"})
        assert booking["status"] == "pending"
    api.extra_headers["X-Forwarded-For"] = new_ip()
    reset.run_reset(api, ws, out_dir=tmp_path, today=TODAY)
    assert api.call("GET", f"/workspaces/{ws}/tasks") == []
    assert api.call("GET", f"/workspaces/{ws}/action-requests?status=pending") == []
    statuses = api.call("POST", f"/data-sources/{store}/query",
                        {"sql": "select status from referrals where referral_id = 'R-001'"})["rows"]
    assert statuses == [{"status": "sent"}], referral


def test_setup_publishes_the_command_center(tmp_path):
    api, ws = owner_api("setup-app@demo.test")
    ids = _run(api, ws, tmp_path)
    live = api.call("GET", f"/workspaces/{ws}/live-apps/command-center")
    pages = [p["path"] for p in live["definition"]["pages"]]
    assert pages == ["today", "patients", "patient", "labs", "messages", "schedule"]
    assert live["theme"]["primary"] == "#0F766E"
    agents = {b["config"].get("agent_id") for p in live["definition"]["pages"] for r in p["rows"] for b in r["blocks"]}
    assert set(ids["workflows"].values()) - {None} <= agents | {ids["workflows"]["Lab & Results Coordinator"]}
    for page in live["definition"]["pages"]:  # every data block loads through the app, as the physician sees it
        for row in page["rows"]:
            for block in row["blocks"]:
                if block["type"] in ("metric", "table", "chart", "object_table", "object_search"):
                    data = api.call("POST", f"/apps/{ids['app_id']}/blocks/{block['id']}/data", {"search": "Sharma"})
                    assert data is not None, block["id"]
                    if block["type"] == "object_search":  # no graph in these tests: a calm state, not an error
                        assert data["state"] == "graph_off", data


def test_command_center_forms_ask_for_their_inputs(tmp_path):
    api, ws = owner_api("setup-forms@demo.test")
    ids = _run(api, ws, tmp_path)
    wanted = {"prep": ["patient_id"], "lab_step": ["followup_id", "step", "decision"], "lab_check": [], "brief_run": [],
              "book": ["patient_id", "reason", "minutes"], "doc": [], "remind": []}
    for block, inputs in wanted.items():
        agent = api.call("GET", f"/apps/{ids['app_id']}/blocks/{block}/agent")
        assert agent["inputs"] == inputs, block


def test_reset_cancels_runs_left_waiting(tmp_path, monkeypatch):
    import app.services.runs as runs_service
    from app.db import SessionLocal
    from app.models import RunRecord

    class Handle:
        async def cancel(self):
            return None

    class Temporal:
        def get_workflow_handle(self, _id):
            return Handle()

    async def fake():
        return Temporal()

    monkeypatch.setattr(runs_service, "get_temporal_client", fake)
    api, ws = owner_api("reset-runs@demo.test")
    ids = _run(api, ws, tmp_path)
    with SessionLocal() as db:  # a rehearsal left a note waiting for approval
        run = RunRecord(graph_id=ids["workflows"]["Clinical Documentation Assistant"], workflow_id="wf-left-waiting",
                        status="paused", input={})
        db.add(run)
        db.commit()
        run_id = run.id
    api.extra_headers["X-Forwarded-For"] = new_ip()
    reset.run_reset(api, ws, out_dir=tmp_path, today=TODAY)
    with SessionLocal() as db:
        assert db.get(RunRecord, run_id).status in ("cancelling", "cancelled")


def test_reset_refuses_to_skip_the_ehr_silently(tmp_path):
    import pytest

    from demo.medical_office.client import SetupError

    api, ws = owner_api("reset-ehr@demo.test")
    with pytest.raises(SetupError, match="FHIR_SIM_ADMIN_TOKEN"):
        reset.run_reset(api, ws, out_dir=tmp_path, today=TODAY, fhir_root="http://127.0.0.1:8090", fhir_admin_token=None)
