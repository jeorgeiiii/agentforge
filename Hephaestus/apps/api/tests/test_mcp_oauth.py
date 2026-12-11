"""OAuth sign-in to Hephaestus's MCP endpoint - the flow Claude Desktop / claude.ai / Claude Code use."""
import base64
import hashlib
import secrets
import uuid
from urllib.parse import parse_qs, urlparse

import pytest

from app.config import get_settings
from app.services import mcp_oauth
from tests.test_api import _headers, _signup

CALLBACK = "https://claude.ai/api/mcp/auth_callback"


def _pkce():
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


@pytest.fixture
def person(client):
    token = _signup(client, f"oauthmcp{uuid.uuid4().hex[:8]}@example.com")
    ws = client.get("/workspaces", headers=_headers(token)).json()[0]["id"]
    return token, ws


def _rpc(method):
    return {"jsonrpc": "2.0", "id": 1, "method": method}


def _register(client, redirect=CALLBACK, **extra):
    return client.post("/oauth/register", json={"client_name": "Claude", "redirect_uris": [redirect], **extra},
                       headers=_headers())


def _sign_in(client, token, ws, *, approve=True, scope="mcp"):
    """Register, authorize, consent -> (client_id, code, verifier)."""
    client_id = _register(client).json()["client_id"]
    verifier, challenge = _pkce()
    resource = f"{mcp_oauth.issuer()}/mcp/{ws}"
    started = client.get("/oauth/authorize", params={
        "response_type": "code", "client_id": client_id, "redirect_uri": CALLBACK, "state": "xyz",
        "code_challenge": challenge, "code_challenge_method": "S256", "scope": scope, "resource": resource},
        headers=_headers(), follow_redirects=False)
    assert started.status_code == 302, started.text
    consent = urlparse(started.headers["location"])
    assert f"{consent.scheme}://{consent.netloc}" == get_settings().public_app_url.rstrip("/")
    blob = parse_qs(consent.query)["request"][0]
    info = client.get("/oauth/authorize/info", params={"request": blob}, headers=_headers(token)).json()
    assert info["client_name"] == "Claude" and info["fixed_workspace"] == ws and [w["id"] for w in info["workspaces"]] == [ws]
    _sign_in.last_info = info
    answer = client.post("/oauth/authorize/decision", json={"request": blob, "workspace_id": ws, "approve": approve},
                         headers=_headers(token)).json()
    back = urlparse(answer["redirect_to"])
    query = {k: v[0] for k, v in parse_qs(back.query).items()}
    assert f"{back.scheme}://{back.netloc}{back.path}" == CALLBACK and query["state"] == "xyz"
    return client_id, query, verifier


def _token(client, **form):
    return client.post("/oauth/token", data=form, headers=_headers())


def test_the_endpoint_says_where_to_sign_in_and_publishes_its_metadata(client, person):
    _, ws = person
    refused = client.post(f"/mcp/{ws}", json=_rpc("ping"), headers=_headers())
    assert refused.status_code == 401
    header = refused.headers["www-authenticate"]
    assert f'resource_metadata="{mcp_oauth.issuer()}/.well-known/oauth-protected-resource/mcp/{ws}"' in header
    resource = client.get(f"/.well-known/oauth-protected-resource/mcp/{ws}").json()
    assert resource["resource"] == f"{mcp_oauth.issuer()}/mcp/{ws}" and resource["authorization_servers"] == [mcp_oauth.issuer()]
    meta = client.get("/.well-known/oauth-authorization-server").json()
    assert meta["code_challenge_methods_supported"] == ["S256"] and meta["registration_endpoint"].endswith("/oauth/register")


@pytest.mark.parametrize("redirect, ok", [
    (CALLBACK, True), ("http://localhost:33418/callback", True), ("http://127.0.0.1:5000/cb", True),
    ("cursor://anysphere.cursor-retrieval/oauth/callback", True),
    ("http://evil.example.com/cb", False), ("javascript:alert(1)", False), ("data:text/html,x", False),
    ("https://x.example.com/cb#frag", False)])
def test_registration_accepts_only_safe_return_addresses(client, redirect, ok):
    answer = _register(client, redirect)
    assert (answer.status_code == 201) is ok, answer.text
    if ok:
        assert answer.json()["token_endpoint_auth_method"] == "none" and answer.json()["client_id"].startswith("hmo_app_")


def test_sign_in_then_use_the_mcp_endpoint_refresh_and_disconnect(client, person):
    token, ws = person
    client_id, query, verifier = _sign_in(client, token, ws)
    assert query["iss"] == mcp_oauth.issuer()
    wrong = _token(client, grant_type="authorization_code", code=query["code"], client_id=client_id,
                   redirect_uri=CALLBACK, code_verifier="not-the-verifier")
    assert wrong.status_code == 400 and wrong.json()["error"] == "invalid_grant"
    issued = _token(client, grant_type="authorization_code", code=query["code"], client_id=client_id,
                    redirect_uri=CALLBACK, code_verifier=verifier)
    assert issued.status_code == 200 and issued.headers["cache-control"] == "no-store"
    tokens = issued.json()
    bearer = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert client.post(f"/mcp/{ws}", json=_rpc("ping"), headers={**_headers(), **bearer}).json()["result"] == {}
    assert client.post("/mcp/999999", json=_rpc("ping"), headers={**_headers(), **bearer}).status_code == 401   # other workspace

    refreshed = _token(client, grant_type="refresh_token", refresh_token=tokens["refresh_token"], client_id=client_id).json()
    assert refreshed["access_token"] != tokens["access_token"]
    again = _token(client, grant_type="refresh_token", refresh_token=tokens["refresh_token"], client_id=client_id)
    assert again.status_code == 400                                            # rotated: each refresh token works once

    listed = client.get("/oauth/connections", headers=_headers(token)).json()
    assert listed["mcp_base"].endswith("/mcp")
    assert [(c["client_name"], c["workspace_id"]) for c in listed["connections"]] == [("Claude", ws)]
    assert client.delete("/oauth/connections", params={"client_id": client_id, "workspace_id": ws},
                         headers=_headers(token)).status_code == 204
    new_bearer = {"Authorization": f"Bearer {refreshed['access_token']}"}
    assert client.post(f"/mcp/{ws}", json=_rpc("ping"), headers={**_headers(), **new_bearer}).status_code == 401
    assert client.get("/oauth/connections", headers=_headers(token)).json()["connections"] == []


def test_a_code_works_once_and_reuse_ends_the_connection(client, person):
    token, ws = person
    client_id, query, verifier = _sign_in(client, token, ws)
    form = dict(grant_type="authorization_code", code=query["code"], client_id=client_id, redirect_uri=CALLBACK,
                code_verifier=verifier)
    first = _token(client, **form).json()
    assert _token(client, **form).json()["error"] == "invalid_grant"
    bearer = {"Authorization": f"Bearer {first['access_token']}"}
    assert client.post(f"/mcp/{ws}", json=_rpc("ping"), headers={**_headers(), **bearer}).status_code == 401


def test_deny_unknown_apps_and_missing_pkce(client, person):
    token, ws = person
    _, query, _ = _sign_in(client, token, ws, approve=False)
    assert query["error"] == "access_denied" and "code" not in query
    unknown = client.get("/oauth/authorize", params={"response_type": "code", "client_id": "nope",
                                                     "redirect_uri": CALLBACK}, headers=_headers(), follow_redirects=False)
    assert unknown.status_code == 400 and "not registered" in unknown.text            # never redirected
    client_id = _register(client).json()["client_id"]
    no_pkce = client.get("/oauth/authorize", params={"response_type": "code", "client_id": client_id,
                                                     "redirect_uri": CALLBACK, "state": "s"},
                         headers=_headers(), follow_redirects=False)
    assert no_pkce.status_code == 302 and "error=invalid_request" in no_pkce.headers["location"]
    other = client.get("/oauth/authorize", params={"response_type": "code", "client_id": client_id,
                                                   "redirect_uri": "https://evil.example.com/cb", "code_challenge": "x",
                                                   "code_challenge_method": "S256"}, headers=_headers(), follow_redirects=False)
    assert other.status_code == 400                                                     # unregistered return address


def test_a_person_can_only_connect_their_own_workspace(client, person):
    token, ws = person
    client_id = _register(client).json()["client_id"]
    _, challenge = _pkce()
    started = client.get("/oauth/authorize", params={
        "response_type": "code", "client_id": client_id, "redirect_uri": CALLBACK, "code_challenge": challenge,
        "code_challenge_method": "S256"}, headers=_headers(), follow_redirects=False)
    blob = parse_qs(urlparse(started.headers["location"]).query)["request"][0]
    stranger = _signup(client, f"stranger{uuid.uuid4().hex[:8]}@example.com")
    refused = client.post("/oauth/authorize/decision", json={"request": blob, "workspace_id": ws, "approve": True},
                          headers=_headers(stranger))
    assert refused.status_code == 403
    assert client.get("/oauth/authorize/info", params={"request": blob}, headers=_headers()).status_code == 401


# --- least privilege: separate MCP permissions ---------------------------------------------------------------------

def test_a_read_only_sign_in_lists_only_read_access_and_gets_no_workflow_tools(client, person):
    token, ws = person
    client_id, query, verifier = _sign_in(client, token, ws, scope="mcp:read")
    info = _sign_in.last_info
    assert info["scope"] == "mcp:read" and not any("Run the workflows" in line for line in info["access"])
    tokens = _token(client, grant_type="authorization_code", code=query["code"], code_verifier=verifier,
                    client_id=client_id, redirect_uri=CALLBACK).json()
    assert tokens["scope"] == "mcp:read"
    refreshed = _token(client, grant_type="refresh_token", refresh_token=tokens["refresh_token"], client_id=client_id).json()
    assert refreshed["scope"] == "mcp:read"   # a refresh never widens the permission
    call = client.post(f"/mcp/{ws}", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                            "params": {"name": "run_anything_1", "arguments": {}}},
                       headers={**_headers(), "Authorization": f"Bearer {refreshed['access_token']}"}).json()
    assert "may not use" in str(call)


def test_unknown_permissions_are_refused_and_plain_mcp_means_both(client, person):
    assert mcp_oauth.parse_scope("mcp") == "mcp:run mcp:read" and mcp_oauth.parse_scope("") == "mcp:run mcp:read"
    assert mcp_oauth.parse_scope("mcp:read") == "mcp:read" and mcp_oauth.parse_scope("mcp:admin") is None
