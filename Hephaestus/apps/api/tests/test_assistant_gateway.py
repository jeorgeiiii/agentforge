"""Platform gaps 4 + 5: the editor assistant goes through the API's model gateway - signed-in builder, workspace token
limits, audit (model only) and token counting; AI proposals count too."""
import json

import httpx
import pytest

from app.db import SessionLocal
from app.models import AiUsageRecord, AuditEventRecord, WorkspaceRecord

from .test_api import _headers, _signup

SIMPLE = {"nodes": [{"id": "start", "type": "start", "config": {}}, {"id": "end", "type": "end", "config": {}}],
          "edges": [{"source": "start", "target": "end"}]}


@pytest.fixture
def fake_provider(monkeypatch):
    from app import hephaestus
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "groq_api_key", "gsk_server_side_only")
    sent = []

    class Client:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, headers=None, json=None):
            sent.append({"url": url, "headers": headers, "body": json})
            return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}],
                                             "usage": {"prompt_tokens": 1200, "completion_tokens": 80}},
                                  request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return sent


def _ask(client, token, **extra):
    body = {"payload": {"messages": [{"role": "user", "content": "SECRET PROMPT TEXT"}], "max_tokens": 99999}, **extra}
    return client.post("/hephaestus/llm", headers=_headers(token), json=body)


def test_builders_go_through_the_gateway_and_tokens_are_counted(client, fake_provider):
    owner = _signup(client, "gw@assistant.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    graph = client.post("/graphs", headers=_headers(owner), json={"name": "x", "workspace_id": ws, "definition": SIMPLE}).json()["id"]
    r = _ask(client, owner, graph_id=graph)
    assert r.status_code == 200, r.text
    assert r.json()["choices"][0]["message"]["content"] == "ok"
    assert fake_provider[0]["headers"]["Authorization"] == "Bearer gsk_server_side_only"   # the key stays in the API
    assert fake_provider[0]["body"]["max_tokens"] == 4000                                    # capped
    assert "gsk_server_side_only" not in r.text
    with SessionLocal() as db:
        [use] = db.query(AiUsageRecord).filter_by(workspace_id=ws).all()
        assert (use.source, use.input_tokens, use.output_tokens) == ("assistant", 1200, 80)
        event = db.query(AuditEventRecord).filter_by(action="assistant.call", workspace_id=ws).one()
        assert "SECRET PROMPT TEXT" not in json.dumps(event.details)                          # never the prompt


def test_the_assistant_stops_when_the_workspace_token_limit_is_used_up(client, fake_provider):
    owner = _signup(client, "gw-quota@assistant.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    with SessionLocal() as db:
        db.get(WorkspaceRecord, ws).limits = {"tokens_per_day": 1000}
        db.commit()
    assert _ask(client, owner, workspace_id=ws).status_code == 200                           # 1,280 tokens used
    blocked = _ask(client, owner, workspace_id=ws)
    assert blocked.status_code == 429 and "token limit" in blocked.text and len(fake_provider) == 1


def test_people_without_a_builder_role_or_another_workspace_are_refused(client, fake_provider):
    owner = _signup(client, "gw-iso@assistant.test")
    rival = _signup(client, "gw-rival@assistant.test")
    rival_ws = client.get("/workspaces", headers=_headers(rival)).json()[0]["id"]
    rival_graph = client.post("/graphs", headers=_headers(rival), json={"name": "x", "workspace_id": rival_ws,
                                                                        "definition": SIMPLE}).json()["id"]
    assert _ask(client, owner, graph_id=rival_graph).status_code == 403          # can't spend another company's quota
    assert _ask(client, owner, workspace_id=rival_ws).status_code == 403
    assert client.post("/hephaestus/llm", json={"payload": {"messages": []}}).status_code in (401, 403)
