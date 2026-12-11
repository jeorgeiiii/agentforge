"""The graph store behind every HelixDB call (HelixDB slice, task 2): an in-memory store for tests and demos and the
HTTP store for a real HelixDB server (run against one when TEST_HELIX_URL is set)."""
import os
import uuid

import pytest

from app.config import Settings, get_settings
from app.services import helix
from app.services.helix import GraphNode
from app.services.production import review_settings

STORES = ["memory"] + (["http"] if os.environ.get("TEST_HELIX_URL") else [])


@pytest.fixture(params=STORES)
def store(request):
    if request.param == "memory":
        return helix.MemoryGraph()
    return helix.HttpHelix(os.environ["TEST_HELIX_URL"])


def _ws():  # a fresh workspace number, so runs against a shared server don't see each other
    return uuid.uuid4().int % 10**9 + 1000


def _vec(*values):
    return [*values] + [0.0] * (4 - len(values))


def test_upsert_and_hashes(store):
    ws = _ws()
    store.upsert_nodes(ws, "patient", [GraphNode("P-1", 7, "h1", _vec(1)), GraphNode("P-2", 7, None, None)])
    store.upsert_nodes(ws, "patient", [GraphNode("P-1", 7, "h2", _vec(0, 1))])  # updated in place
    assert store.node_hashes(ws, "patient") == {"P-1": "h2", "P-2": None}


def test_delete_nodes_keeps_the_rest(store):
    ws = _ws()
    store.upsert_nodes(ws, "patient", [GraphNode(k, 7, None, None) for k in ("a", "b", "c")])
    assert store.delete_nodes(ws, "patient", {"a", "c"}) == 2
    assert set(store.node_hashes(ws, "patient")) == {"b"}
    store.delete_nodes(ws, "patient")
    assert store.node_hashes(ws, "patient") == {}


def test_similar_ranks_by_cosine(store):
    ws = _ws()
    store.upsert_nodes(ws, "referral", [GraphNode("near", 1, "x", _vec(1, 0.1)), GraphNode("far", 1, "y", _vec(0, 1)),
                                        GraphNode("none", 1, None, None)])
    ranked = store.similar(ws, "referral", _vec(1, 0), 5)
    assert [k for k, _ in ranked] == ["near", "far"] and ranked[0][1] > ranked[1][1]


def test_neighbours_both_directions(store):
    ws = _ws()
    store.upsert_nodes(ws, "patient", [GraphNode("P-1", 1, None, None), GraphNode("P-2", 1, None, None)])
    store.upsert_nodes(ws, "referral", [GraphNode(k, 1, None, None) for k in ("R-1", "R-2", "R-3")])
    store.replace_edges(ws, "referral_patient", "referral", "patient", [("R-1", "P-1"), ("R-2", "P-1"), ("R-3", "P-2")])
    assert store.neighbours(ws, "referral_patient", "patient", ["P-1"], "in") == {"P-1": ["R-1", "R-2"]}
    assert store.neighbours(ws, "referral_patient", "referral", ["R-3", "R-1"], "out") == {"R-3": ["P-2"], "R-1": ["P-1"]}
    store.replace_edges(ws, "referral_patient", "referral", "patient", [("R-3", "P-1")])  # replaces, not adds
    assert store.neighbours(ws, "referral_patient", "patient", ["P-1", "P-2"], "in") == {"P-1": ["R-3"], "P-2": []}
    store.delete_link(ws, "referral_patient")
    assert store.neighbours(ws, "referral_patient", "patient", ["P-1"], "in") == {"P-1": []}


def test_workspaces_never_mix(store):
    a, b = _ws(), _ws()
    for ws in (a, b):
        store.upsert_nodes(ws, "patient", [GraphNode("P-1", ws, f"h{ws}", _vec(1))])
        store.upsert_nodes(ws, "referral", [GraphNode("R-1", ws, None, None)])
        store.replace_edges(ws, "referral_patient", "referral", "patient", [("R-1", "P-1")])
    assert store.node_hashes(a, "patient") == {"P-1": f"h{a}"}
    assert len(store.similar(a, "patient", _vec(1), 10)) == 1
    store.delete_workspace(a)
    assert store.node_hashes(a, "patient") == {} and store.node_hashes(b, "patient") == {"P-1": f"h{b}"}
    assert store.neighbours(b, "referral_patient", "patient", ["P-1"], "in") == {"P-1": ["R-1"]}


def test_delete_source(store):
    ws = _ws()
    store.upsert_nodes(ws, "patient", [GraphNode("P-1", 1, None, None), GraphNode("P-2", 2, None, None)])
    store.delete_source(ws, 1)
    assert set(store.node_hashes(ws, "patient")) == {"P-2"}


def test_off_means_none_and_require_raises(monkeypatch):
    monkeypatch.setattr(get_settings(), "helix_url", "")
    assert helix.get_store() is None
    with pytest.raises(helix.GraphUnavailable) as error:
        helix.require_store()
    assert error.value.status_code == 503
    assert error.value.message == "Graph search is not available right now; use find or related."


def test_memory_url_gives_one_shared_store(monkeypatch):
    monkeypatch.setattr(get_settings(), "helix_url", "memory://")
    assert isinstance(helix.get_store(), helix.MemoryGraph) and helix.get_store() is helix.get_store()
    assert helix.require_store() is helix.get_store()


def test_an_unreachable_server_is_unavailable(monkeypatch):
    monkeypatch.setattr(get_settings(), "helix_url", "http://127.0.0.1:9")
    with pytest.raises(helix.GraphUnavailable):
        helix.require_store()


def test_memory_url_refused_in_production():
    from tests.test_production import _settings
    assert any("HELIX_URL" in b for b in review_settings(_settings(helix_url="memory://")).blockers)
    assert not any("HELIX_URL" in b for b in review_settings(_settings(helix_url="http://helixdb:6969")).blockers)


def test_http_requests_are_well_formed_and_scoped(monkeypatch):
    """Without a server: every HTTP request builds, goes to /v2/query, and names the workspace."""
    import json

    import httpx
    sent = []

    def fake_post(url, content, timeout, headers):
        sent.append((url, json.loads(content), headers))
        return httpx.Response(200, json={"n": [], "s": [], "k0": []})
    monkeypatch.setattr(helix.httpx, "post", fake_post)
    store = helix.HttpHelix("http://helix.test:6969", "secret")
    store.upsert_nodes(42, "patient", [GraphNode("P-1", 1, "h", _vec(1))])
    store.delete_nodes(42, "patient", {"P-1"})
    store.replace_edges(42, "referral_patient", "referral", "patient", [("R-1", "P-1")])
    store.similar(42, "patient", _vec(1), 5)
    store.neighbours(42, "referral_patient", "patient", ["P-1"], "in")
    store.delete_workspace(42)
    store.delete_source(42, 1)
    assert sent and all(url == "http://helix.test:6969/v2/query" for url, _, _ in sent)
    assert all(h["Authorization"] == "Bearer secret" for _, _, h in sent)
    for _, body, _ in sent:
        text = json.dumps(body)
        assert body["request_type"] in ("read", "write")
        if "create_index" not in text:
            assert '"ws"' in text and '{"i64": 42}' in text, text[:300]


# --- final review fixes ---------------------------------------------------------------------------------------

def _capture(monkeypatch, reply):
    import json

    import httpx
    sent = []

    def fake_post(url, content, timeout, headers):
        body = json.loads(content)
        sent.append(body)
        return httpx.Response(200, json=reply(body))
    monkeypatch.setattr(helix.httpx, "post", fake_post)
    return sent


def test_http_upsert_clears_the_vector_when_the_text_is_gone(monkeypatch):
    import json
    sent = _capture(monkeypatch, lambda body: {"n": [{"key": "P-1", "text_hash": "old"}]})
    helix.HttpHelix("http://h.test").upsert_nodes(5, "referral", [GraphNode("P-1", 1, None, None)])
    writes = [json.dumps(b) for b in sent if b["request_type"] == "write" and "create_index" not in json.dumps(b)]
    assert writes and '"remove_property"' in writes[-1] and '"vec"' in writes[-1]


def test_http_replace_edges_adds_new_before_dropping_old(monkeypatch):
    import json
    sent = _capture(monkeypatch, lambda body: {})
    helix.HttpHelix("http://h.test").replace_edges(5, "referral_patient", "referral", "patient", [("R-1", "P-1")])
    bodies = [json.dumps(b) for b in sent]
    add = next(i for i, b in enumerate(bodies) if '"add_e"' in b)
    drop = next(i for i, b in enumerate(bodies) if '"drop"' in b)
    assert add < drop and '"gen"' in bodies[add] and '"gen"' in bodies[drop]


def test_http_similar_ranks_by_order_not_a_distance_field(monkeypatch):
    import json
    sent = _capture(monkeypatch, lambda body: {"s": [{"key": "a", "ws": 5}, {"key": "b", "ws": 5}, {"key": "c", "ws": 6}]})
    ranked = helix.HttpHelix("http://h.test").similar(5, "referral", _vec(1), 5)
    assert [k for k, _ in ranked] == ["a", "b"] and ranked[0][1] > ranked[1][1]
    assert "$distance" not in json.dumps(sent[-1])
