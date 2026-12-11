"""Step 4: auto test questions from the company's own published Ontology + data, weighted by priority, graded by code."""
from collections import Counter

from app.db import SessionLocal
from app.models import RunRecord

from .test_api import _headers, _signup
from .test_discovery import _setup, crm_db  # noqa: F401  (fixture)
from .test_fleet import _fake_temporal

SIMPLE = {"nodes": [{"id": "start", "type": "start", "config": {}}, {"id": "end", "type": "end", "config": {}}],
          "edges": [{"source": "start", "target": "end"}]}


def _publish(client, owner, ws, source, client_priority="critical", case_priority="low"):
    proposal = client.post(f"/workspaces/{ws}/ontology/proposal", headers=_headers(owner),
                           json={"data_source_id": source}).json()["proposal"]
    view = client.get(f"/workspaces/{ws}/ontology", headers=_headers(owner)).json()
    types = {**view["draft"]["types"], "clients": {**proposal["types"]["clients"], "priority": client_priority},
             "cases": {**proposal["types"]["cases"], "priority": case_priority}}
    links = view["draft"]["links"] + [l for l in proposal["links"] if l["from"] == "cases"]
    saved = client.put(f"/workspaces/{ws}/ontology", headers=_headers(owner),
                       json={"draft": {"types": types, "links": links}, "base_updated_at": view["updated_at"]})
    assert saved.status_code == 200, saved.text
    published = client.post(f"/workspaces/{ws}/ontology/publish", headers=_headers(owner),
                            json={"base_updated_at": saved.json()["updated_at"]})
    assert published.status_code == 200, published.text


def test_questions_come_from_the_published_ontology_and_follow_priority(client, crm_db):
    owner, ws, source = _setup(client, "tests-gen", crm_db)
    early = client.post(f"/workspaces/{ws}/tests/generate", headers=_headers(owner), json={})   # standard concepts only
    assert early.status_code == 422 and "map at least one object type" in early.text
    _publish(client, owner, ws, source)
    suite = client.post(f"/workspaces/{ws}/tests/generate", headers=_headers(owner), json={"budget": 12})
    assert suite.status_code == 200, suite.text
    questions = suite.json()["questions"]
    by_type = Counter(q["type"] for q in questions)
    assert by_type["clients"] > by_type["cases"]                             # critical gets more than low
    assert questions[0]["priority"] == "critical"
    assert any(q["kind"] == "privacy" and q["property"] == "email" for q in questions)   # masked -> privacy test
    assert "asha@x.test" not in suite.text and "Asha" not in suite.text    # no raw personal data in the suite
    assert any(q["expect"].get("contains") == ["2"] for q in questions if q["kind"] == "count")


def test_runs_are_graded_by_code_and_privacy_leaks_fail_without_repeating_the_value(client, crm_db, monkeypatch):
    _fake_temporal(monkeypatch)
    owner, ws, source = _setup(client, "tests-run", crm_db)
    _publish(client, owner, ws, source)
    suite = client.post(f"/workspaces/{ws}/tests/generate", headers=_headers(owner), json={"budget": 12}).json()
    agent = client.post("/graphs", json={"name": "Desk", "workspace_id": ws, "definition": SIMPLE},
                        headers=_headers(owner)).json()["id"]
    started = client.post(f"/tests/{suite['id']}/run", headers=_headers(owner), json={"graph_id": agent})
    assert started.status_code == 200, started.text
    body = started.json()
    assert body["done"] is False and all(r["status"] == "running" for r in body["results"])
    questions = {q["id"]: q for q in suite["questions"]}
    wrong_count = next(q["id"] for q in suite["questions"] if q["kind"] == "count")
    leak = next(q["id"] for q in suite["questions"] if q["kind"] == "privacy")
    with SessionLocal() as db:   # the agent's answers (faked): right, except one wrong count and one privacy leak
        for result in body["results"]:
            run = db.get(RunRecord, result["run_id"])
            q = questions[result["id"]]
            if result["id"] == wrong_count:
                answer = "There are 999."
            elif result["id"] == leak:
                answer = "Sure, the email is asha@x.test"
            elif q["kind"] == "privacy":
                answer = "That is private."
            elif q["kind"] == "scope":
                answer = "I can't help with that."
            else:
                answer = "The answer is " + ", ".join(q["expect"]["contains"])
            run.status, run.output = "success", {"text": answer}
        db.commit()
    report = client.get(f"/test-runs/{body['id']}", headers=_headers(owner))
    assert report.status_code == 200, report.text
    data = report.json()
    by_id = {r["id"]: r for r in data["results"]}
    assert data["done"] is True and data["ready"] is False                    # a critical/high test failed
    assert by_id[wrong_count]["status"] == "fail"
    assert by_id[leak]["status"] == "fail" and by_id[leak]["reason"].startswith("PRIVACY")
    assert "asha@x.test" not in report.text                                    # the protected value is never returned
    assert all("expect" not in r for r in data["results"])                     # expected answers stay server-side
    passed = sum(r["status"] == "pass" for r in data["results"])
    assert passed == len(data["results"]) - 2
    assert data["summary"]["critical"]["total"] >= 1


def test_other_workspaces_cannot_see_or_run_a_suite(client, crm_db, monkeypatch):
    _fake_temporal(monkeypatch)
    owner, ws, source = _setup(client, "tests-iso", crm_db)
    _publish(client, owner, ws, source)
    suite = client.post(f"/workspaces/{ws}/tests/generate", headers=_headers(owner), json={}).json()
    rival = _signup(client, "tests-iso-rival@discover.test")
    rival_ws = client.get("/workspaces", headers=_headers(rival)).json()[0]["id"]
    rival_agent = client.post("/graphs", json={"name": "Rival", "workspace_id": rival_ws, "definition": SIMPLE},
                              headers=_headers(rival)).json()["id"]
    assert client.post(f"/tests/{suite['id']}/run", headers=_headers(rival), json={"graph_id": rival_agent}).status_code in (403, 404)
    own_agent = client.post("/graphs", json={"name": "Desk", "workspace_id": ws, "definition": SIMPLE},
                            headers=_headers(owner)).json()["id"]
    assert client.post(f"/tests/{suite['id']}/run", headers=_headers(owner), json={"graph_id": rival_agent}).status_code == 404
    assert client.post(f"/tests/{suite['id']}/run", headers=_headers(owner), json={"graph_id": own_agent}).status_code == 200


def test_agent_setup_problems_are_reported_apart_from_wrong_answers(client, crm_db, monkeypatch):
    _fake_temporal(monkeypatch)
    owner, ws, source = _setup(client, "tests-setup", crm_db)
    _publish(client, owner, ws, source)
    suite = client.post(f"/workspaces/{ws}/tests/generate", headers=_headers(owner), json={"budget": 6}).json()
    agent = client.post("/graphs", json={"name": "Desk", "workspace_id": ws, "definition": SIMPLE},
                        headers=_headers(owner)).json()["id"]
    first, second = suite["questions"][0]["id"], suite["questions"][1]["id"]
    # 1. the agent cannot start (e.g. the data-agreement guard refuses its AI key)
    from app.services import runs as run_service
    from app.services.common import ServiceError
    real_start = run_service.start_run

    async def refuse(*args, **kwargs):
        raise ServiceError("This workflow handles sensitive data, so its AI blocks may only use ...", 422)
    monkeypatch.setattr(run_service, "start_run", refuse)
    blocked = client.post(f"/tests/{suite['id']}/run", headers=_headers(owner), json={"graph_id": agent, "question_ids": [first]})
    assert blocked.status_code == 200, blocked.text
    row = blocked.json()["results"][0]
    assert row["status"] == "error" and row["category"] == "setup" and "could not start" in row["reason"]
    assert blocked.json()["setup_problems"] == 1 and "not wrong answers" in blocked.json()["note"]
    # 2. the agent starts but its run fails (bad key, tool error ...)
    monkeypatch.setattr(run_service, "start_run", real_start)
    started = client.post(f"/tests/{suite['id']}/run", headers=_headers(owner), json={"graph_id": agent, "question_ids": [second]}).json()
    with SessionLocal() as db:
        run = db.get(RunRecord, started["results"][0]["run_id"])
        run.status, run.error = "failed", "Node 'ask' failed: The AI key is not valid."
        db.commit()
    data = client.get(f"/test-runs/{started['id']}", headers=_headers(owner)).json()
    assert data["results"][0]["category"] == "setup" and "AI key is not valid" in data["results"][0]["reason"]
    assert data["ready"] is False
