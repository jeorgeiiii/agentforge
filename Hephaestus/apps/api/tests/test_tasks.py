"""Task / work queue: workflows add follow-ups, people work them in the Tasks inbox."""

from app.db import SessionLocal
from app.models import GraphRecord, RunRecord
from tests.test_api import _headers, _signup

INTERNAL = {"X-Internal-Token": "test-internal-token"}


def _workspace_with_run(client, email, workflow_id):
    owner = _signup(client, email)
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    with SessionLocal() as db:
        graph = GraphRecord(name="Lab tracking", definition={"nodes": [], "edges": []}, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id=workflow_id, status="running", input={}))
        db.commit()
    return owner, ws


def _add(client, workflow_id, tasks):
    return client.post(f"/internal/tasks?workflow_id={workflow_id}", headers=INTERNAL, json={"tasks": tasks})


def test_workflow_tasks_land_in_the_inbox_most_urgent_first(client):
    owner, ws = _workspace_with_run(client, "nurse@tasks.test", "wf-tasks-1")
    made = _add(client, "wf-tasks-1", [
        {"title": "Book follow-up for P-7", "priority": "normal", "assignee": "Front desk"},
        {"title": "Review critical potassium P-3", "priority": "urgent", "assignee": "Dr Rao", "due_in_days": 0,
         "dedupe_key": "lab_result:91", "data": {"result_id": 91}},
    ])
    assert made.status_code == 200, made.text
    assert made.json()["text"] == "2 task(s) created"
    inbox = client.get(f"/workspaces/{ws}/tasks", headers=_headers(owner)).json()
    assert [t["title"] for t in inbox] == ["Review critical potassium P-3", "Book follow-up for P-7"]
    assert inbox[0]["source"] == "Lab tracking" and inbox[0]["data"] == {"result_id": 91}
    mine = client.get(f"/workspaces/{ws}/tasks?assignee=dr rao", headers=_headers(owner)).json()
    assert [t["assignee"] for t in mine] == ["Dr Rao"]


def test_the_same_open_problem_is_not_added_twice(client):
    owner, ws = _workspace_with_run(client, "desk@tasks.test", "wf-tasks-2")
    task = {"title": "Review result 5", "dedupe_key": "lab_result:5"}
    _add(client, "wf-tasks-2", [task])
    again = _add(client, "wf-tasks-2", [task]).json()
    assert again["created"] == [] and len(again["already_open"]) == 1
    task_id = again["already_open"][0]["id"]
    done = client.patch(f"/tasks/{task_id}", headers=_headers(owner), json={"status": "done", "note": "Reviewed"})
    assert done.status_code == 200 and done.json()["completed_at"]
    # once done, the problem coming back is a NEW task
    assert len(_add(client, "wf-tasks-2", [task]).json()["created"]) == 1
    history = client.get(f"/workspaces/{ws}/tasks?status=done", headers=_headers(owner)).json()
    assert [t["note"] for t in history] == ["Reviewed"]


def test_bad_tasks_are_refused_with_a_clear_reason_and_nothing_is_saved(client):
    owner, ws = _workspace_with_run(client, "qa@tasks.test", "wf-tasks-3")
    bad = _add(client, "wf-tasks-3", [{"title": "ok"}, {"title": "x", "priority": "asap"}])
    assert bad.status_code == 422 and "priority must be one of" in bad.json()["detail"]
    assert client.get(f"/workspaces/{ws}/tasks", headers=_headers(owner)).json() == []
    assert _add(client, "unknown-run", [{"title": "x"}]).status_code == 403
    assert client.post("/internal/tasks?workflow_id=wf-tasks-3", json={"tasks": [{"title": "x"}]}).status_code == 403


def test_people_add_tasks_by_hand_and_outsiders_cannot_see_them(client):
    owner, ws = _workspace_with_run(client, "lead@tasks.test", "wf-tasks-4")
    made = client.post(f"/workspaces/{ws}/tasks", headers=_headers(owner), json={"title": "Call the lab"})
    assert made.status_code == 201 and made.json()["source"] == "added by hand"
    outsider = _signup(client, "other@elsewhere-tasks.test")
    assert client.get(f"/workspaces/{ws}/tasks", headers=_headers(outsider)).status_code == 403
    assert client.patch(f"/tasks/{made.json()['id']}", headers=_headers(outsider),
                        json={"status": "done"}).status_code == 403
