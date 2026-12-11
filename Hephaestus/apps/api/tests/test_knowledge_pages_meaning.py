"""Knowledge slice 2: approved pages are found by meaning as well as by words, plus review fixes."""
import io
import zipfile

import pytest

from app.db import SessionLocal
from app.models import KnowledgePageVersionRecord
from app.services import embeddings

from .test_api import _headers
from .test_knowledge import _kb, _knowledge_graph, _page, _team

TOPICS = (("parking", "car", "vehicle", "lot"), ("lunch", "food", "meal"))


def _fake_embed(texts):
    """Two-topic embedder: texts about cars point one way, texts about food the other."""
    out = []
    for text in texts:
        low = text.lower()
        vec = [float(any(w in low for w in words)) for words in TOPICS] + [0.05]
        norm = sum(x * x for x in vec) ** 0.5
        out.append([x / norm for x in vec])
    return out


@pytest.fixture
def meaning(monkeypatch):
    monkeypatch.setattr(embeddings, "embed", _fake_embed)


def _approve(client, token, kb, page):
    r = client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": page["version"]},
                    headers=_headers(token))
    assert r.status_code == 200, r.text
    return r.json()


def _search(client, token, kb, query, **extra):
    return client.post(f"/knowledge/{kb}/search", json={"query": query, **extra}, headers=_headers(token))


def _vectors(page_id):
    with SessionLocal() as db:
        rows = db.query(KnowledgePageVersionRecord).filter_by(page_id=page_id).order_by(
            KnowledgePageVersionRecord.version).all()
        return {r.version: r.embedding for r in rows}


def test_pages_found_by_meaning(client, meaning):
    ws, owner, _ = _team(client, "km-meaning")
    kb = _kb(client, owner, ws)
    _approve(client, owner, kb, _page(client, owner, kb, title="Visitor parking", body="Visitors use lot B."))
    _approve(client, owner, kb, _page(client, owner, kb, title="Staff meals", body="Lunch is at one."))
    r = _search(client, owner, kb, "where should I leave my car")
    assert r.status_code == 200, r.text
    assert [p["title"] for p in r.json()["pages"]] == ["Visitor parking"]


def test_exact_words_still_rank_above_meaning(client, meaning):
    ws, owner, _ = _team(client, "km-words")
    kb = _kb(client, owner, ws)
    _approve(client, owner, kb, _page(client, owner, kb, title="Visitor parking", body="Visitors use lot B."))
    _approve(client, owner, kb, _page(client, owner, kb, title="Car seats for children", body="Ask at the desk."))
    titles = [p["title"] for p in _search(client, owner, kb, "children car seats").json()["pages"]]
    assert titles[0] == "Car seats for children"


def test_vector_follows_the_approved_version(client, meaning):
    ws, owner, _ = _team(client, "km-version")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb, title="Visitor parking", body="Visitors use lot B.")
    _approve(client, owner, kb, page)
    r = client.put(f"/knowledge/{kb}/pages/{page['id']}", json={"title": "Staff meals", "type": "policy", "body": "Lunch is at one."},
                   headers=_headers(owner))
    assert r.status_code == 200, r.text
    vectors = _vectors(page["id"])
    assert vectors[1] is not None and vectors[2] is None  # the unapproved draft is not embedded
    assert [p["title"] for p in _search(client, owner, kb, "my car").json()["pages"]] == ["Visitor parking"]
    assert _search(client, owner, kb, "food").json()["pages"] == []


def test_old_pages_get_a_vector_on_first_search(client, meaning):
    ws, owner, _ = _team(client, "km-old")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb, title="Visitor parking", body="Visitors use lot B.")
    _approve(client, owner, kb, page)
    with SessionLocal() as db:  # as if approved before slice 2
        db.query(KnowledgePageVersionRecord).filter_by(page_id=page["id"]).update({"embedding": None})
        db.commit()
    assert [p["title"] for p in _search(client, owner, kb, "my vehicle").json()["pages"]] == ["Visitor parking"]
    assert _vectors(page["id"])[1] is not None


@pytest.mark.parametrize("limit", ["ten", [3], {"n": 1}])
def test_non_numeric_limit_is_a_422(client, limit):
    ws, owner, _ = _team(client, f"km-limit-{type(limit).__name__}")
    kb = _kb(client, owner, ws)
    r = _search(client, owner, kb, "parking", limit=limit)
    assert r.status_code == 422 and "limit" in r.json()["detail"]


def _bundle():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pages/parking.md", "---\ntype: policy\ntitle: Visitor parking\n---\nVisitors use lot B.\n")
    return buf.getvalue()


def test_reimporting_an_unchanged_bundle_changes_nothing(client):
    ws, owner, _ = _team(client, "km-reimport")
    kb = _kb(client, owner, ws)
    for _ in range(2):
        result = client.post(f"/knowledge/{kb}/import", files={"file": ("b.zip", _bundle(), "application/zip")},
                             headers=_headers(owner)).json()
    assert result == {"created": 0, "updated": 0, "unchanged": 1, "problems": []}
    page = client.get(f"/knowledge/{kb}/pages", headers=_headers(owner)).json()[0]
    assert page["version"] == 1


def test_agent_card_names_only_its_workspaces_knowledge(client):
    ws, owner, _ = _team(client, "km-card-a")
    other_ws, other_owner, _ = _team(client, "km-card-b")
    secret = _kb(client, other_owner, other_ws, name="Other clinic secrets")
    gid = _knowledge_graph(client, owner, ws, secret)
    card = client.get(f"/graphs/{gid}/card", headers=_headers(owner)).json()
    assert "Other clinic secrets" not in str(card)


# ----------------------------------------------------------------- final review fixes

def test_reimport_with_dates_and_heading_titles_is_unchanged(client):
    ws, owner, _ = _team(client, "km-reimport-meta")
    kb = _kb(client, owner, ws)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("pages/parking.md", "---\r\ntype: policy\r\nreviewed: 2026-01-01\r\n---\r\n# Visitor parking\r\nLot B.\r\n")
    for _ in range(2):
        result = client.post(f"/knowledge/{kb}/import", files={"file": ("b.zip", buf.getvalue(), "application/zip")},
                             headers=_headers(owner)).json()
    assert result["unchanged"] == 1 and result["updated"] == 0, result


def test_infinite_limit_is_a_422(client):
    ws, owner, _ = _team(client, "km-limit-inf")
    kb = _kb(client, owner, ws)
    r = client.post(f"/knowledge/{kb}/search", content='{"query": "parking", "limit": Infinity}',
                    headers={**_headers(owner), "Content-Type": "application/json"})
    assert r.status_code == 422


def test_common_words_do_not_outrank_meaning(client, meaning):
    ws, owner, _ = _team(client, "km-stop")
    kb = _kb(client, owner, ws)
    _approve(client, owner, kb, _page(client, owner, kb, title="Visitor parking", body="Visitors use lot B."))
    _approve(client, owner, kb, _page(client, owner, kb, title="Staff meals",
                                      body="What the team does and how and where, for all of you, and what for."))
    titles = [p["title"] for p in _search(client, owner, kb, "what and how for the you all does car").json()["pages"]]
    assert titles[0] == "Visitor parking"


def test_page_meaning_threshold_follows_the_embedder(monkeypatch):
    from app.services import knowledge
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "knowledge_embeddings", "local")
    local = knowledge.min_page_meaning()
    monkeypatch.setattr(get_settings(), "knowledge_embeddings", "hash")
    assert knowledge.min_page_meaning() == 0.30 and local > 0.30


def test_approval_works_when_the_embedder_is_down(client, monkeypatch):
    def broken(texts):
        raise RuntimeError("model not downloaded")
    ws, owner, _ = _team(client, "km-down")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb, title="Visitor parking", body="Visitors use lot B.")
    monkeypatch.setattr(embeddings, "embed", broken)
    assert _approve(client, owner, kb, page)["status"] == "approved"
    r = _search(client, owner, kb, "parking")
    assert r.status_code == 200 and [p["title"] for p in r.json()["pages"]] == ["Visitor parking"]


def test_agent_card_names_only_its_workspaces_databases_and_keys(client):
    ws, owner, _ = _team(client, "km-card-db-a")
    other_ws, other_owner, _ = _team(client, "km-card-db-b")
    key = client.post("/credentials", json={"name": "Other clinic key", "type": "api_key", "workspace_id": other_ws,
                                            "data": {"api_key": "sk-test-123456789"}}, headers=_headers(other_owner)).json()
    nodes = [{"id": "start", "type": "start", "config": {}},
             {"id": "ai", "type": "llm", "config": {"prompt": "hi", "model": "gpt-x", "credential_id": key["id"]}},
             {"id": "end", "type": "end", "config": {}}]
    edges = [{"source": "start", "target": "ai"}, {"source": "ai", "target": "end"}]
    gid = client.post("/graphs", json={"name": "x", "workspace_id": ws, "definition": {"nodes": nodes, "edges": edges}},
                      headers=_headers(owner)).json()["id"]
    card = client.get(f"/graphs/{gid}/card", headers=_headers(owner)).json()
    assert "Other clinic key" not in str(card)
