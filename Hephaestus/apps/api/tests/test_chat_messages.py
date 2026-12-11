"""The builder's assistant chat history (/chat/{session}/messages) is private to people who can edit that workflow."""
from app.db import SessionLocal
from app.models import ChatMessageRecord

from .test_api import _headers, _signup


def _workflow(client, token):
    ws = client.get("/workspaces", headers=_headers(token)).json()[0]["id"]
    return client.post("/graphs", json={"name": "Flow", "workspace_id": ws}, headers=_headers(token)).json()["id"]


def test_assistant_history_needs_sign_in_and_edit_access(client):
    owner = _signup(client, "chatmsg-owner@example.com")
    gid = _workflow(client, owner)
    saved = client.post(f"/chat/{gid}/messages", json={"session_id": str(gid), "role": "user", "content": "hello"},
                        headers=_headers(owner))
    assert saved.status_code == 201, saved.text
    assert [m["content"] for m in client.get(f"/chat/{gid}/messages", headers=_headers(owner)).json()] == ["hello"]
    client.cookies.clear()
    assert client.get(f"/chat/{gid}/messages", headers=_headers()).status_code in (401, 404)  # 401 when sign-in is required
    outsider = _signup(client, "chatmsg-outsider@example.com")
    assert client.get(f"/chat/{gid}/messages", headers=_headers(outsider)).status_code == 404
    assert client.delete(f"/chat/{gid}/messages", headers=_headers(outsider)).status_code == 404
    assert client.post(f"/chat/{gid}/messages", json={"session_id": str(gid), "role": "user", "content": "x"},
                       headers=_headers(outsider)).status_code == 404


def test_agent_memory_is_not_reachable_through_assistant_history(client):
    owner = _signup(client, "chatmsg-mem@example.com")
    gid = _workflow(client, owner)
    with SessionLocal() as db:
        db.add(ChatMessageRecord(session_id=f"{gid}|patient-chat|abc", role="user", content="my medicines"))
        db.commit()
    r = client.get(f"/chat/{gid}|patient-chat|abc/messages", headers=_headers(owner))
    assert r.status_code == 404
    assert "my medicines" not in str(client.get(f"/chat/{gid}/messages", headers=_headers(owner)).json())
