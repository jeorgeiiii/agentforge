"""Every API route is checked twice, so a new route without an access check fails CI:

1. Signed out (AUTH_REQUIRED=true): nothing answers 2xx except the routes in PUBLIC.
2. Signed in as an outsider (a member of another workspace): nothing answers 2xx for the victim's ids, except
   routes in OWN_SCOPE, which only ever return the caller's own data or static catalogs.

Adding a route? Make it refuse both, or add it to one of the lists below with the reason.
"""
import re
import sqlite3
import tempfile
from pathlib import Path

import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.main import app
from app.models import CredentialRecord, RunRecord

from .test_api import _headers, _signup

# Signed out is fine: health checks, sign-in itself, and catalogs with no customer data.
PUBLIC = {
    ("GET", "/health"): "load balancer health check",
    ("GET", "/health/ready"): "readiness check",
    ("POST", "/auth/logout"): "clearing your own cookie",
    ("GET", "/platform/modules"): "which products this deployment shows; needed before sign-in",
    ("GET", "/app-block-types"): "static catalog of app blocks",
    ("GET", "/node-types"): "static catalog of workflow blocks",
    ("POST", "/expressions/validate"): "pure syntax check of an expression; reads nothing",
    ("GET", "/integrations"): "static catalog of connectors",
    ("GET", "/credentials/oauth/options"): "static catalog of sign-ins + the redirect address (no workspace data)",
    ("GET", "/.well-known/oauth-authorization-server"): "OAuth server metadata (RFC 8414) - public by design",
    ("GET", "/.well-known/oauth-authorization-server/{rest}"): "OAuth server metadata (RFC 8414) - public by design",
    ("GET", "/.well-known/openid-configuration"): "OAuth server metadata - public by design",
    ("GET", "/.well-known/oauth-protected-resource"): "MCP resource metadata (RFC 9728) - public by design",
    ("GET", "/.well-known/oauth-protected-resource/{rest}"): "MCP resource metadata (RFC 9728) - public by design",
    ("POST", "/oauth/revoke"): "token revocation (RFC 7009): always 200, ends only the given token's connection",
    ("GET", "/business-concepts"): "static catalog of business concepts",
    ("GET", "/packs"): "static catalog of domain packs",
}
# Signed in as an outsider is fine: these return only the caller's own things.
OWN_SCOPE = {
    ("GET", "/audit"): "the caller's own activity",
    ("GET", "/workspaces"): "the caller's own workspaces",
    ("GET", "/oauth/connections"): "the caller's own connected MCP apps",
    ("POST", "/auth/logout-all"): "signs out the caller's own sessions",
    ("GET", "/auth/me"): "the caller's own account",
    ("GET", "/data-stores/capabilities"): "which store kinds this server can create; no workspace data",
    ("GET", "/auth/api-keys"): "the caller's own API keys",
    ("POST", "/auth/api-keys"): "creates an API key for the caller",
    ("GET", "/graphs"): "agents in the caller's workspaces",
    ("GET", "/usage"): "usage of the caller's workspaces",
    ("GET", "/credentials"): "saved keys of the caller's workspaces",
    ("GET", "/files"): "files of the caller's workspaces",
    ("POST", "/files/uploads"): "starts an upload into the caller's own workspace",
    ("POST", "/auth/mfa/setup"): "starts two-step sign-in for the caller's own account",
    ("POST", "/platform/test-email"): "sends one test email to the caller's own address (owners of their own workspace)",
}
# Nothing is skipped wholesale: routes protected by a secret in the URL (webhooks, chat links, invitations) or the
# worker's header token answer 401/403/404 to a wrong secret, so they are checked like the rest.
TOKEN_ROUTES = re.compile(r"(?!)")  # matches nothing


def _routes():
    for path, ops in app.openapi()["paths"].items():
        if path.startswith("/api/") or path.startswith("/__"):
            continue  # the same routes again under /api; routes that other tests add for themselves
        for method in ops:
            yield method.upper(), path


def _fill(path: str, ids: dict[str, int]) -> str:
    def value(match):
        key = match.group(1)
        return str(ids.get(key, 1)) if key in ids or key.endswith("id") or key == "version" else "x"
    return re.sub(r"\{([^}]+)\}", value, path)


def test_signed_out_requests_get_nothing(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_required", True)
    client.cookies.clear()
    leaks = []
    for method, path in _routes():
        if (method, path) in PUBLIC or TOKEN_ROUTES.match(path):
            continue
        r = client.request(method, _fill(path, {}), json={}, headers=_headers())
        if 200 <= r.status_code < 300:
            leaks.append(f"{method} {path} -> {r.status_code}")
    assert leaks == [], "Signed-out requests answered: " + "; ".join(leaks)


@pytest.fixture
def victim(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_sources_allow_sqlite", True)
    owner = _signup(client, "victim@route-security.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    gid = client.post("/graphs", json={"name": "Secret", "workspace_id": ws}, headers=_headers(owner)).json()["id"]
    client.post(f"/graphs/{gid}/publish", json={}, headers=_headers(owner))
    path = Path(tempfile.mkdtemp()) / "victim.db"
    with sqlite3.connect(path) as conn:
        conn.execute("create table t (a text)")
        conn.execute("insert into t values ('secret')")
    ds = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner),
                     json={"name": "V", "url": f"sqlite:///{path.as_posix()}", "description": "d"}).json()["id"]
    app_id = client.post(f"/workspaces/{ws}/apps", json={"name": "A", "slug": "victim-app"},
                         headers=_headers(owner)).json()["id"]
    client.post(f"/workspaces/{ws}/tasks", json={"title": "secret task"}, headers=_headers(owner))
    kb = client.post(f"/workspaces/{ws}/knowledge", json={"name": "Secret policies"}, headers=_headers(owner)).json()["id"]
    page = client.post(f"/knowledge/{kb}/pages", json={"title": "Secret", "type": "policy", "body": "secret"},
                       headers=_headers(owner)).json()["id"]
    client.post(f"/knowledge/{kb}/pages/{page}/approve", json={"version": 1}, headers=_headers(owner))
    document = client.post(f"/knowledge/{kb}/documents", files={"file": ("s.txt", b"secret text", "text/plain")},
                           headers=_headers(owner)).json()["id"]
    with SessionLocal() as db:
        run = RunRecord(graph_id=gid, workflow_id="route-security-run", status="success", input={"x": 1},
                        output={"secret": 1}, trigger_kind="manual", graph_version=1)
        db.add_all([run, CredentialRecord(workspace_id=ws, name="victim key", type="api_key", encrypted_data="x")])
        db.commit()
        run_id = run.id
    return {"workspace_id": ws, "graph_id": gid, "gid": gid, "run_id": run_id, "source_id": ds,
            "data_source_id": ds, "app_id": app_id, "kb_id": kb, "page_id": page, "document_id": document}


def test_outsiders_get_nothing_of_another_workspace(client, victim, monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_required", True)  # production: no single-user shortcuts
    outsider = _signup(client, "outsider@route-security.test")
    leaks = []
    for method, path in _routes():
        if (method, path) in PUBLIC or (method, path) in OWN_SCOPE or TOKEN_ROUTES.match(path):
            continue
        r = client.request(method, _fill(path, victim), json={}, headers=_headers(outsider))
        if 200 <= r.status_code < 300:
            leaks.append(f"{method} {path} -> {r.status_code}")
    assert leaks == [], "An outsider got an answer from: " + "; ".join(leaks)


def test_the_lists_only_name_routes_that_exist():
    routes = set(_routes())
    stale = [f"{m} {p}" for m, p in [*PUBLIC, *OWN_SCOPE] if (m, p) not in routes]
    assert stale == [], f"Remove these from the allow-lists: {stale}"
