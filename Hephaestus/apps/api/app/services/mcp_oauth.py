"""Sign in to Hephaestus's MCP endpoint with OAuth - how Claude Desktop, claude.ai and Claude Code add Hephaestus as a
custom connector (MCP authorization: OAuth 2.1 + PKCE, RFC 8414 / 9728 metadata, RFC 7591 client registration).

  1. The app calls /mcp/{workspace} without a token -> 401 + WWW-Authenticate pointing at the resource metadata.
  2. It reads /.well-known/oauth-protected-resource[...] and /.well-known/oauth-authorization-server.
  3. It registers itself (POST /oauth/register) - a public client: no secret, PKCE on every sign-in.
  4. GET /oauth/authorize checks the request and sends the person to the web app's consent page (signed in there);
     they choose the workspace and allow or deny. Allow -> a one-time code (5 minutes) back to the app.
  5. POST /oauth/token: code + PKCE verifier -> access token (1 hour) + refresh token (30 days, rotated on use).
Every code and token is for ONE person and ONE workspace, acts with that person's role there, is stored only as a
SHA-256, and can be revoked from the MCP panel ("Connected apps").
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode, urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import McpOAuthClientRecord, McpOAuthTokenRecord, UserRecord, WorkspaceRecord
from .common import as_utc, now_utc

SCOPE = "mcp"                          # older single permission: means both of the two below
SCOPES = ("mcp:run", "mcp:read")       # run the exposed workflows / read-only look-ups (least privilege)
SCOPE_TEXT = {"mcp:run": ["Run the workflows this workspace exposes as MCP tools", "Check those runs"],
              "mcp:read": ["Look up business objects (read-only), if your role allows it", "Check runs"]}
CODE_TTL = timedelta(minutes=5)
REQUEST_TTL = timedelta(minutes=10)    # time to answer the consent page
ACCESS_TTL = timedelta(hours=1)
REFRESH_TTL = timedelta(days=30)
PREFIX = {"code": "hmo_c_", "access": "hmo_at_", "refresh": "hmo_rt_"}
MAX_REDIRECT_URIS = 10
_UNSAFE_SCHEMES = {"javascript", "data", "file", "vbscript", "blob", "about", "ftp", "ws", "wss", "http"}
_MCP_PATH = re.compile(r"/mcp/(\d+)/?$")


class OAuthError(Exception):
    """An OAuth error answer ({"error", "error_description"})."""

    def __init__(self, error: str, description: str, status: int = 400):
        super().__init__(description)
        self.error, self.description, self.status = error, description, status


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issuer() -> str:
    return get_settings().public_base_url.rstrip("/")


def server_metadata() -> dict[str, Any]:
    """RFC 8414: where to register, sign in and get tokens."""
    base = issuer()
    return {
        "issuer": base,
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/oauth/token",
        "registration_endpoint": f"{base}/oauth/register",
        "revocation_endpoint": f"{base}/oauth/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "scopes_supported": [*SCOPES, SCOPE],
        "service_documentation": f"{get_settings().public_app_url.rstrip('/')}/skills",
    }


def resource_metadata(resource: str) -> dict[str, Any]:
    """RFC 9728: this MCP address is protected by Hephaestus's own sign-in."""
    return {"resource": resource, "authorization_servers": [issuer()], "bearer_methods_supported": ["header"],
            "scopes_supported": [*SCOPES, SCOPE], "resource_name": "Hephaestus"}


def parse_scope(raw: Any) -> str | None:
    """Requested permissions -> "mcp:run mcp:read" style (None = unknown permission). Nothing asked = both."""
    asked = str(raw or "").split() or [SCOPE]
    if any(s not in (*SCOPES, SCOPE) for s in asked):
        return None
    wanted = set(SCOPES) if SCOPE in asked else set(asked)
    return " ".join(s for s in SCOPES if s in wanted)


def tool_rights(scope: str) -> set[str]:
    """Token / key permissions -> what the MCP server allows: {"run", "read"}."""
    return {s.split(":", 1)[1] for s in str(scope or "").split() if s in SCOPES}


def workspace_of_resource(resource: Any) -> int | None:
    match = _MCP_PATH.search(urlsplit(str(resource or "")).path) if resource else None
    return int(match.group(1)) if match else None


# ------------------------------------------------------------------------------------------------ registration

def redirect_uri_allowed(uri: Any) -> bool:
    """https anywhere; http only to this computer (Claude Code, desktop apps); an app's own scheme (cursor://);
    never javascript:, data:, file: ..."""
    if not isinstance(uri, str) or not uri or len(uri) > 500 or any(c.isspace() for c in uri):
        return False
    parts = urlsplit(uri)
    scheme = parts.scheme.lower()
    if parts.fragment or not scheme:
        return False
    if scheme == "https":
        return bool(parts.hostname)
    if scheme == "http":
        return parts.hostname in ("localhost", "127.0.0.1", "::1")
    return scheme not in _UNSAFE_SCHEMES and re.fullmatch(r"[a-z][a-z0-9+.-]*", scheme) is not None


def register_client(db: Session, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise OAuthError("invalid_client_metadata", "The registration must be a JSON object.")
    uris = payload.get("redirect_uris")
    if not isinstance(uris, list) or not uris or len(uris) > MAX_REDIRECT_URIS:
        raise OAuthError("invalid_redirect_uri", f"Give 1 to {MAX_REDIRECT_URIS} redirect_uris.")
    bad = [u for u in uris if not redirect_uri_allowed(u)]
    if bad:
        raise OAuthError("invalid_redirect_uri", f"Not allowed as a redirect address: {str(bad[0])[:100]}")
    method = payload.get("token_endpoint_auth_method", "none")
    if method != "none":
        raise OAuthError("invalid_client_metadata", "Only public clients (token_endpoint_auth_method 'none', with "
                                                    "PKCE) can register.")
    grants = payload.get("grant_types") or ["authorization_code", "refresh_token"]
    if not isinstance(grants, list) or any(g not in ("authorization_code", "refresh_token") for g in grants):
        raise OAuthError("invalid_client_metadata", "grant_types: authorization_code and refresh_token only.")
    name = str(payload.get("client_name") or "MCP app").strip()[:200]
    record = McpOAuthClientRecord(client_id=f"hmo_app_{secrets.token_urlsafe(18)}", client_name=name,
                                  redirect_uris=list(uris))
    db.add(record)
    db.commit()
    return {"client_id": record.client_id, "client_id_issued_at": int(as_utc(record.created_at).timestamp()),
            "client_name": name, "redirect_uris": record.redirect_uris, "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"], "scope": SCOPE}


def _client(db: Session, client_id: Any) -> McpOAuthClientRecord | None:
    if not isinstance(client_id, str) or not client_id:
        return None
    return db.scalar(select(McpOAuthClientRecord).where(McpOAuthClientRecord.client_id == client_id))


# ------------------------------------------------------------------------------------------------ authorize + consent

def _redirect(uri: str, **params: Any) -> str:
    joiner = "&" if urlsplit(uri).query else "?"
    return uri + joiner + urlencode({k: v for k, v in params.items() if v is not None})


def start_authorize(db: Session, params: dict[str, Any]) -> str:
    """Checks the app's request; returns where to send the browser: the consent page, or (for a request that names a
    known app and its registered redirect address) back to the app with an error. Raises OAuthError when the app or
    redirect address can't be trusted - then the error is shown, never redirected."""
    from .credentials import encrypt_value

    client = _client(db, params.get("client_id"))
    if client is None:
        raise OAuthError("invalid_client", "This app is not registered with Hephaestus. Add the connector again.")
    redirect_uri = params.get("redirect_uri") or (client.redirect_uris[0] if len(client.redirect_uris) == 1 else None)
    if redirect_uri not in client.redirect_uris:
        raise OAuthError("invalid_request", "The redirect address is not one this app registered.")
    state = params.get("state")
    if params.get("response_type") != "code":
        return _redirect(redirect_uri, error="unsupported_response_type", state=state)
    if not params.get("code_challenge") or params.get("code_challenge_method") != "S256":
        return _redirect(redirect_uri, error="invalid_request", error_description="PKCE (S256) is required.", state=state)
    scope = parse_scope(params.get("scope"))
    if scope is None:
        return _redirect(redirect_uri, error="invalid_scope", state=state)
    resource = params.get("resource")
    if resource and workspace_of_resource(resource) is None:
        return _redirect(redirect_uri, error="invalid_target", state=state)
    blob = encrypt_value(json.dumps({"c": client.client_id, "r": redirect_uri, "s": state,
                                     "ch": str(params["code_challenge"])[:128], "res": resource, "sc": scope,
                                     "exp": (now_utc() + REQUEST_TTL).isoformat()}))
    return f"{get_settings().public_app_url.rstrip('/')}/oauth/consent?" + urlencode({"request": blob})


def _read_request(blob: Any) -> dict[str, Any]:
    from datetime import datetime

    from .credentials import decrypt_value

    try:
        request = json.loads(decrypt_value(str(blob)))
    except Exception as error:   # noqa: BLE001 - broken or altered
        raise OAuthError("invalid_request", "This sign-in request is not valid. Start again from the app.") from error
    if datetime.fromisoformat(request["exp"]) < now_utc():
        raise OAuthError("invalid_request", "This sign-in request expired. Start again from the app.")
    return request


def _member_workspaces(db: Session, user: UserRecord) -> list[WorkspaceRecord]:
    from .authz import list_workspaces_for_user

    return [w for w, _ in list_workspaces_for_user(db, user.id)]


def consent_info(db: Session, user: UserRecord, blob: Any) -> dict[str, Any]:
    request = _read_request(blob)
    client = _client(db, request["c"])
    if client is None:
        raise OAuthError("invalid_client", "This app is no longer registered.")
    fixed = workspace_of_resource(request.get("res"))
    workspaces = [{"id": w.id, "name": w.name} for w in _member_workspaces(db, user)
                  if fixed is None or w.id == fixed]
    scope = request.get("sc") or " ".join(SCOPES)
    access = list(dict.fromkeys(line for s in scope.split() for line in SCOPE_TEXT.get(s, [])))
    return {"client_name": client.client_name, "redirect_host": urlsplit(request["r"]).netloc or request["r"][:60],
            "workspaces": workspaces, "fixed_workspace": fixed, "scope": scope, "access": access}


def decide(db: Session, user: UserRecord, blob: Any, workspace_id: Any, approve: bool) -> str:
    """The person's answer -> the address to send the browser to (back to the app)."""
    request = _read_request(blob)
    if _client(db, request["c"]) is None:
        raise OAuthError("invalid_client", "This app is no longer registered.")
    if not approve:
        return _redirect(request["r"], error="access_denied", state=request.get("s"), iss=issuer())
    fixed = workspace_of_resource(request.get("res"))
    try:
        workspace_id = int(workspace_id)
    except (TypeError, ValueError) as error:
        raise OAuthError("invalid_request", "Choose a workspace.") from error
    if workspace_id not in {w.id for w in _member_workspaces(db, user)} or (fixed is not None and workspace_id != fixed):
        raise OAuthError("access_denied", "You can only connect a workspace you are a member of (the one the app asked for).",
                         403)
    code = PREFIX["code"] + secrets.token_urlsafe(32)
    db.add(McpOAuthTokenRecord(kind="code", token_hash=_hash(code), client_id=request["c"], user_id=user.id,
                               workspace_id=workspace_id, redirect_uri=request["r"], code_challenge=request["ch"],
                               resource=request.get("res"), scope=request.get("sc") or " ".join(SCOPES),
                               expires_at=now_utc() + CODE_TTL))
    db.commit()
    return _redirect(request["r"], code=code, state=request.get("s"), iss=issuer())


# ------------------------------------------------------------------------------------------------ tokens

def _issue(db: Session, client_id: str, user_id: int, workspace_id: int, resource: str | None,
           scope: str) -> dict[str, Any]:
    access = PREFIX["access"] + secrets.token_urlsafe(32)
    refresh = PREFIX["refresh"] + secrets.token_urlsafe(32)
    now = now_utc()
    for kind, raw, ttl in (("access", access, ACCESS_TTL), ("refresh", refresh, REFRESH_TTL)):
        db.add(McpOAuthTokenRecord(kind=kind, token_hash=_hash(raw), client_id=client_id, user_id=user_id,
                                   workspace_id=workspace_id, resource=resource, scope=scope, expires_at=now + ttl))
    db.commit()
    return {"access_token": access, "token_type": "Bearer", "expires_in": int(ACCESS_TTL.total_seconds()),
            "refresh_token": refresh, "scope": scope}


def _find(db: Session, kind: str, raw: Any) -> McpOAuthTokenRecord | None:
    if not isinstance(raw, str) or not raw.startswith(PREFIX[kind]):
        return None
    return db.scalar(select(McpOAuthTokenRecord).where(McpOAuthTokenRecord.token_hash == _hash(raw),
                                                       McpOAuthTokenRecord.kind == kind))


def _revoke_connection(db: Session, client_id: str, user_id: int, workspace_id: int) -> int:
    rows = db.scalars(select(McpOAuthTokenRecord).where(
        McpOAuthTokenRecord.client_id == client_id, McpOAuthTokenRecord.user_id == user_id,
        McpOAuthTokenRecord.workspace_id == workspace_id, McpOAuthTokenRecord.kind.in_(("access", "refresh")),
        McpOAuthTokenRecord.revoked_at.is_(None))).all()
    for row in rows:
        row.revoked_at = now_utc()
    db.commit()
    return len(rows)


def exchange(db: Session, form: dict[str, Any]) -> dict[str, Any]:
    grant = form.get("grant_type")
    client_id = form.get("client_id")
    if _client(db, client_id) is None:
        raise OAuthError("invalid_client", "Unknown client_id.", 401)
    if grant == "authorization_code":
        code = _find(db, "code", form.get("code"))
        if code is None or code.client_id != client_id:
            raise OAuthError("invalid_grant", "Unknown sign-in code.")
        if code.used_at is not None:   # a code used twice: someone copied it - end what it gave
            _revoke_connection(db, code.client_id, code.user_id, code.workspace_id)
            raise OAuthError("invalid_grant", "This sign-in code was already used.")
        if as_utc(code.expires_at) < now_utc():
            raise OAuthError("invalid_grant", "This sign-in code expired. Sign in again.")
        if form.get("redirect_uri") not in (None, code.redirect_uri):
            raise OAuthError("invalid_grant", "redirect_uri does not match the sign-in.")
        verifier = str(form.get("code_verifier") or "")
        expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        if not verifier or not secrets.compare_digest(expected, code.code_challenge or ""):
            raise OAuthError("invalid_grant", "The PKCE code_verifier does not match.")
        code.used_at = now_utc()
        db.commit()
        return _issue(db, code.client_id, code.user_id, code.workspace_id, code.resource, code.scope)
    if grant == "refresh_token":
        old = _find(db, "refresh", form.get("refresh_token"))
        if old is None or old.client_id != client_id or old.revoked_at is not None or as_utc(old.expires_at) < now_utc():
            raise OAuthError("invalid_grant", "The refresh token is not valid. Sign in again.")
        old.revoked_at = now_utc()   # rotated: each refresh token works once
        return _issue(db, old.client_id, old.user_id, old.workspace_id, old.resource, old.scope)
    raise OAuthError("unsupported_grant_type", "Use authorization_code or refresh_token.")


def revoke_token(db: Session, raw: Any) -> None:
    """RFC 7009: revoking either token ends that connection (always answered with 200)."""
    for kind in ("access", "refresh"):
        row = _find(db, kind, raw)
        if row is not None:
            _revoke_connection(db, row.client_id, row.user_id, row.workspace_id)
            return


def access_for_token(db: Session, raw: Any, workspace_id: int) -> tuple[UserRecord, set[str]] | None:
    """(the person, what the token allows: {"run", "read"}) - only for a live access token of THIS workspace."""
    row = _find(db, "access", raw)
    if row is None or row.revoked_at is not None or as_utc(row.expires_at) < now_utc() or row.workspace_id != workspace_id:
        return None
    user = db.get(UserRecord, row.user_id)
    return (user, tool_rights(row.scope)) if user is not None and user.is_active else None


def user_for_access_token(db: Session, raw: Any, workspace_id: int) -> UserRecord | None:
    found = access_for_token(db, raw, workspace_id)
    return found[0] if found else None


# ------------------------------------------------------------------------------------------------ connected apps

def connections(db: Session, user: UserRecord) -> list[dict[str, Any]]:
    """The person's connected apps: one row per app and workspace that still has a live refresh token."""
    rows = db.scalars(select(McpOAuthTokenRecord).where(
        McpOAuthTokenRecord.user_id == user.id, McpOAuthTokenRecord.kind == "refresh",
        McpOAuthTokenRecord.revoked_at.is_(None))).all()
    names = {c.client_id: c.client_name for c in db.scalars(select(McpOAuthClientRecord).where(
        McpOAuthClientRecord.client_id.in_({r.client_id for r in rows})))}
    out: dict[tuple[str, int], dict[str, Any]] = {}
    for row in rows:
        if as_utc(row.expires_at) < now_utc():
            continue
        entry = out.setdefault((row.client_id, row.workspace_id), {
            "client_id": row.client_id, "client_name": names.get(row.client_id, "MCP app"),
            "workspace_id": row.workspace_id, "connected_at": as_utc(row.created_at), "scope": row.scope})
        entry["connected_at"] = max(entry["connected_at"], as_utc(row.created_at))
    return sorted(out.values(), key=lambda e: e["connected_at"], reverse=True)


def disconnect(db: Session, user: UserRecord, client_id: str, workspace_id: int) -> int:
    return _revoke_connection(db, client_id, user.id, workspace_id)
