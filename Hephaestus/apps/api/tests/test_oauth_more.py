"""Ready-made sign-ins (YouTube, Microsoft, LinkedIn) and "OAuth2 API" for any service."""
import base64
import json
import socket
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import CredentialRecord
from app.services import credentials as svc
from tests.test_api import _headers, _signup

PUBLIC = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
PRIVATE = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]


@pytest.fixture
def owner(client, monkeypatch):
    import uuid

    token = _signup(client, f"oauth{uuid.uuid4().hex[:8]}@example.com")
    ws = client.get("/workspaces", headers=_headers(token)).json()[0]["id"]
    real = socket.getaddrinfo

    def fake_dns(host, *args, **kwargs):   # no real lookups: *.example.com is public, *.internal is private
        if host.endswith(".example.com"):
            return PUBLIC
        if host.endswith(".internal"):
            return PRIVATE
        return real(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", fake_dns)
    return token, ws


CUSTOM = {"authorize_url": "https://auth.example.com/oauth/authorize", "token_url": "https://auth.example.com/oauth/token",
          "client_id": "my-app", "client_secret": "s3cret", "scopes": "read_user offline_access",
          "extra": {"audience": "api"}}


def _start(client, token, ws, **body):
    return client.post("/credentials/oauth/start", headers=_headers(token),
                       json={"credential_name": "My service", "workspace_id": ws, **body})


def test_options_list_the_ready_made_sign_ins_and_the_redirect_address(client, owner, monkeypatch):
    token, _ = owner
    monkeypatch.setattr(get_settings(), "oauth_google_client_id", "g-id")
    monkeypatch.setattr(get_settings(), "oauth_google_client_secret", "g-secret")
    options = client.get("/credentials/oauth/options", headers=_headers(token)).json()
    assert options["redirect_uri"].endswith("/credentials/oauth/callback")
    by_id = {p["id"]: p for p in options["presets"]}
    assert by_id["youtube_read"]["available"] is True and by_id["microsoft_mail_read"]["available"] is False
    assert options["providers"]["linkedin"] is False


def test_a_preset_decides_provider_and_scopes(client, owner, monkeypatch):
    token, ws = owner
    monkeypatch.setattr(get_settings(), "oauth_google_client_id", "g-id")
    monkeypatch.setattr(get_settings(), "oauth_google_client_secret", "g-secret")
    started = _start(client, token, ws, preset="youtube_read", scopes=["https://www.googleapis.com/auth/drive"])
    url = urlparse(started.json()["authorize_url"])
    assert url.netloc == "accounts.google.com"
    assert parse_qs(url.query)["scope"] == ["https://www.googleapis.com/auth/youtube.readonly"]   # not the browser's
    assert _start(client, token, ws, preset="microsoft_profile").status_code == 503   # no Microsoft app keys here
    assert _start(client, token, ws, preset="nope").status_code == 404


def test_oauth2_api_for_any_service_end_to_end_with_refresh(client, owner, monkeypatch):
    token, ws = owner
    calls = []

    def token_server(request: httpx.Request) -> httpx.Response:
        form = dict(parse_qs(request.content.decode()))
        calls.append({"auth": request.headers.get("authorization"), "form": {k: v[0] for k, v in form.items()}})
        n = len(calls)
        return httpx.Response(200, json={"access_token": f"at-{n}", "refresh_token": "rt", "expires_in": 3600,
                                         "token_type": "bearer"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(svc.httpx, "AsyncClient",
                        lambda **kw: real_client(transport=httpx.MockTransport(token_server), **kw))
    started = _start(client, token, ws, custom={**CUSTOM, "client_auth": "basic"})
    assert started.status_code == 200, started.text
    url = urlparse(started.json()["authorize_url"])
    query = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert url.netloc == "auth.example.com" and query["client_id"] == "my-app"
    assert query["scope"] == "read_user offline_access" and query["audience"] == "api"
    assert query["code_challenge_method"] == "S256"
    page = client.get(f"/credentials/oauth/callback?state={query['state']}&code=abc")
    assert page.status_code == 200 and "Connected" in page.text
    first = calls[0]
    assert first["auth"] == "Basic " + base64.b64encode(b"my-app:s3cret").decode()   # Basic: not in the body
    assert first["form"]["code"] == "abc" and "code_verifier" in first["form"] and "client_secret" not in first["form"]
    with SessionLocal() as db:
        record = db.query(CredentialRecord).filter_by(name="My service", workspace_id=ws).one()
        data = json.loads(svc.decrypt_value(record.encrypted_data))
        assert data["provider"] == "custom" and data["access_token"] == "at-1"
        assert data["custom"]["token_url"] == CUSTOM["token_url"] and data["custom"]["client_secret"] == "s3cret"
        credential_id = record.id
    refreshed = client.post(f"/credentials/{credential_id}/refresh", headers=_headers(token))
    assert refreshed.status_code == 200, refreshed.text
    assert calls[1]["form"]["grant_type"] == "refresh_token" and calls[1]["form"]["refresh_token"] == "rt"
    with SessionLocal() as db:
        assert json.loads(svc.decrypt_value(db.get(CredentialRecord, credential_id).encrypted_data))["access_token"] == "at-2"


@pytest.mark.parametrize("change, message", [
    ({"token_url": "http://auth.example.com/token"}, "https"),
    ({"token_url": "https://tokens.internal/token"}, "public address"),
    ({"authorize_url": "https://user:pw@auth.example.com/a"}, "plain https"),
    ({"extra": {"redirect_uri": "https://evil.example.com"}}, "Extra sign-in fields"),
    ({"client_id": ""}, "client ID"),
    ({"scopes": ["has space"]}, "Scopes"),
    ({"client_secret": "", "pkce": False}, "needs PKCE"),
])
def test_unsafe_or_incomplete_settings_are_refused(client, owner, change, message):
    token, ws = owner
    refused = _start(client, token, ws, custom={**CUSTOM, **change})
    assert refused.status_code == 422 and message in refused.json()["detail"]
