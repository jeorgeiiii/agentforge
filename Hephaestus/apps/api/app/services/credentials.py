"""Cluster 9 - Credentials & secrets vault.

Secret payloads are JSON-encoded and encrypted with AES-256-GCM. Ciphertexts
carry a key id (``v1:<kid>:<nonce>:<ciphertext>``) so the master key can be
rotated: put the old key in CREDENTIALS_PREVIOUS_KEYS, set the new one as
CREDENTIALS_MASTER_KEY, then call ``rotate_master_key``.
Decrypted values are only ever returned to the worker (internal endpoint),
never to the browser.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import CredentialRecord, OAuthStateRecord

from .permissions import require
from .common import Forbidden, NotFound, ServiceError, as_utc, now_utc

CREDENTIAL_TYPES = ("api_key", "bearer", "basic", "header", "oauth2", "custom")


# ----------------------------------------------------------- low-level crypto


def _decode_key(raw: str) -> bytes:
    try:
        key = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    except (ValueError, TypeError) as error:
        raise ServiceError("Credentials master key is not valid base64.", 500) from error
    if len(key) != 32:
        raise ServiceError("Credentials master key must be 32 bytes (urlsafe base64).", 500)
    return key


def _keyring() -> tuple[str, dict[str, bytes]]:
    settings = get_settings()
    if not settings.credentials_master_key:
        raise ServiceError(
            "Credential vault is not configured. Set CREDENTIALS_MASTER_KEY (32 random bytes, urlsafe base64).", 503
        )
    keys = {settings.credentials_master_key_id: _decode_key(settings.credentials_master_key)}
    for entry in filter(None, (e.strip() for e in settings.credentials_previous_keys.split(","))):
        kid, _, raw = entry.partition(":")
        keys.setdefault(kid, _decode_key(raw))
    return settings.credentials_master_key_id, keys


def encrypt_value(plaintext: str, *, key: bytes | None = None, key_id: str | None = None) -> str:
    """AES-GCM encrypt with the current master key (or an explicit one)."""
    if key is None:
        key_id, keys = _keyring()
        key = keys[key_id]
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), key_id.encode())
    b64 = lambda b: base64.urlsafe_b64encode(b).decode()  # noqa: E731
    return f"v1:{key_id}:{b64(nonce)}:{b64(ciphertext)}"


def decrypt_value(token: str) -> str:
    try:
        version, key_id, nonce, ciphertext = token.split(":")
    except ValueError as error:
        raise ServiceError("Corrupt encrypted value.", 500) from error
    if version != "v1":
        raise ServiceError("Unsupported encryption version.", 500)
    _, keys = _keyring()
    if key_id not in keys:
        raise ServiceError(f"Encryption key '{key_id}' is not available; add it to CREDENTIALS_PREVIOUS_KEYS.", 500)
    plaintext = AESGCM(keys[key_id]).decrypt(
        base64.urlsafe_b64decode(nonce), base64.urlsafe_b64decode(ciphertext), key_id.encode()
    )
    return plaintext.decode("utf-8")


def rotate_master_key(db: Session, new_key: str | None = None, new_key_id: str | None = None) -> int:
    """Re-encrypt every credential (and pending OAuth state) with the current or a supplied key."""
    if new_key is not None:
        if not new_key_id:
            raise ServiceError("new_key_id is required with new_key.", 422)
        key, key_id = _decode_key(new_key), new_key_id
    else:
        key_id, keys = _keyring()
        key = keys[key_id]
    count = 0
    for record in db.scalars(select(CredentialRecord)):
        record.encrypted_data = encrypt_value(decrypt_value(record.encrypted_data), key=key, key_id=key_id)
        count += 1
    for state in db.scalars(select(OAuthStateRecord)):
        state.encrypted_verifier = encrypt_value(decrypt_value(state.encrypted_verifier), key=key, key_id=key_id)
        if state.encrypted_config:   # an "OAuth2 API" sign-in in progress
            state.encrypted_config = encrypt_value(decrypt_value(state.encrypted_config), key=key, key_id=key_id)
    db.commit()
    return count


# ------------------------------------------------------------- access checks


def check_access(db: Session, user_id: int | None, workspace_id: int | None, required: str) -> None:
    if workspace_id is None:
        if get_settings().auth_required:
            raise Forbidden("Credentials must belong to a workspace.")
        return
    require(db, user_id, workspace_id, "build.credentials.manage" if required != "viewer" else "build.credentials.view")


def load_credential(db: Session, credential_id: int) -> CredentialRecord:
    record = db.get(CredentialRecord, credential_id)
    if record is None:
        raise NotFound("Credential not found.")
    return record


# ------------------------------------------------------------------- CRUD


def create_credential(
    db: Session, user_id: int | None, *, name: str, type: str, data: dict[str, Any], workspace_id: int | None = None
) -> CredentialRecord:
    """Encrypt the secret payload and store it, linked to a workspace."""
    if type not in CREDENTIAL_TYPES:
        raise ServiceError(f"type must be one of {list(CREDENTIAL_TYPES)}.", 422)
    check_access(db, user_id, workspace_id, "editor")
    record = CredentialRecord(
        workspace_id=workspace_id, name=name.strip()[:200], type=type, encrypted_data=encrypt_value(json.dumps(data))
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def check_credential_for_run(db: Session, credential_id: int, workflow_id: str | None) -> None:
    """A run may only use saved keys of its own workflow's workspace.

    Without this, a workflow could reference another team's key by its number. workflow_id is required
    when AUTH_REQUIRED=true (production); legacy single-user mode may omit it.
    """
    from ..models import GraphRecord, RunRecord

    if not workflow_id:
        if get_settings().auth_required:
            raise Forbidden("The run is unknown, so its saved key can't be used.")
        return
    run = db.query(RunRecord).filter_by(workflow_id=workflow_id).one_or_none()
    graph = db.get(GraphRecord, run.graph_id) if run else None
    if graph is None:
        raise Forbidden("The run is unknown, so its saved key can't be used.")
    if load_credential(db, credential_id).workspace_id != graph.workspace_id:
        raise Forbidden("This saved key belongs to another workspace.")


def get_credential(db: Session, credential_id: int) -> dict[str, Any]:
    """Fetch and DECRYPT a credential. Only for the runtime (internal endpoint), never the UI."""
    record = load_credential(db, credential_id)
    return {"id": record.id, "name": record.name, "type": record.type, "data": json.loads(decrypt_value(record.encrypted_data))}


def update_credential(
    db: Session, user_id: int | None, credential_id: int, *, name: str | None = None, data: dict[str, Any] | None = None
) -> CredentialRecord:
    record = load_credential(db, credential_id)
    check_access(db, user_id, record.workspace_id, "editor")
    if name is not None:
        record.name = name.strip()[:200]
    if data is not None:
        record.encrypted_data = encrypt_value(json.dumps(data))
        record.secret_changed_at = now_utc()   # a new secret: the rotation clock starts again
    db.commit()
    db.refresh(record)
    return record


def delete_credential(db: Session, user_id: int | None, credential_id: int) -> None:
    """Remove a credential. Nodes still referencing its id will fail until updated."""
    record = load_credential(db, credential_id)
    check_access(db, user_id, record.workspace_id, "editor")
    db.delete(record)
    db.commit()


def list_credentials_for_workspace(db: Session, user_id: int | None, workspace_id: int | None) -> list[CredentialRecord]:
    """Names/types only - secret values are never returned to the UI."""
    check_access(db, user_id, workspace_id, "viewer")
    condition = (
        CredentialRecord.workspace_id.is_(None) if workspace_id is None else CredentialRecord.workspace_id == workspace_id
    )
    return list(db.scalars(select(CredentialRecord).where(condition).order_by(CredentialRecord.name)))


# ------------------------------------------------------------------- OAuth2

OAUTH_PROVIDERS: dict[str, dict[str, Any]] = {
    "google": {
        "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "default_scopes": ["openid", "email"],
        "extra": {"access_type": "offline", "prompt": "consent"},
    },
    "github": {
        "authorize_url": "https://github.com/login/oauth/authorize",
        "token_url": "https://github.com/login/oauth/access_token",
        "default_scopes": ["read:user"],
        "extra": {},
    },
    "slack": {
        "authorize_url": "https://slack.com/oauth/v2/authorize",
        "token_url": "https://slack.com/api/oauth.v2.access",
        "default_scopes": ["chat:write"],
        "extra": {},
    },
    # Microsoft 365 / Entra ID (work, school and personal accounts): offline_access gives a refresh token
    "microsoft": {
        "authorize_url": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "token_url": "https://login.microsoftonline.com/common/oauth2/v2.0/token",
        "default_scopes": ["offline_access", "User.Read"],
        "extra": {},
    },
    "linkedin": {
        "authorize_url": "https://www.linkedin.com/oauth/v2/authorization",
        "token_url": "https://www.linkedin.com/oauth/v2/accessToken",
        "default_scopes": ["openid", "profile", "email"],
        "extra": {},
    },
}

# Ready-made sign-ins: a provider + exactly the permissions a common job needs (the browser can't widen them).
OAUTH_PRESETS: dict[str, dict[str, Any]] = {
    # one "Sign in with Google" for the Gmail, Google Drive and Google Sheets blocks together: exactly the scopes
    # those three integrations ask for one by one (tests/test_google_signin.py keeps the two lists equal)
    "google_workspace": {"label": "Google (Gmail, Drive, Sheets)", "provider": "google",
                         "scopes": ["openid", "email",
                                    "https://www.googleapis.com/auth/gmail.readonly",
                                    "https://www.googleapis.com/auth/gmail.compose",
                                    "https://www.googleapis.com/auth/drive.readonly",
                                    "https://www.googleapis.com/auth/drive.file",
                                    "https://www.googleapis.com/auth/spreadsheets"]},
    "youtube_read": {"label": "YouTube (read)", "provider": "google",
                     "scopes": ["https://www.googleapis.com/auth/youtube.readonly"]},
    "youtube_manage": {"label": "YouTube (manage videos and playlists)", "provider": "google",
                       "scopes": ["https://www.googleapis.com/auth/youtube"]},
    "microsoft_profile": {"label": "Microsoft (profile)", "provider": "microsoft",
                          "scopes": ["offline_access", "User.Read"]},
    "microsoft_mail_read": {"label": "Microsoft Outlook mail (read)", "provider": "microsoft",
                            "scopes": ["offline_access", "User.Read", "Mail.Read"]},
    "linkedin_profile": {"label": "LinkedIn (profile)", "provider": "linkedin", "scopes": ["openid", "profile", "email"]},
    "linkedin_post": {"label": "LinkedIn (post as you)", "provider": "linkedin",
                      "scopes": ["openid", "profile", "w_member_social"]},
}

# "OAuth2 API" for any other service: the person gives the service's addresses and app keys (see custom_oauth_config)
CUSTOM_PROVIDER = "custom"
CLIENT_AUTH = ("body", "basic")   # client id + secret in the form body, or as HTTP Basic auth (RFC 6749 2.3.1)


_RESERVED_PARAMS = {"client_id", "client_secret", "redirect_uri", "response_type", "scope", "state", "code_challenge",
                    "code_challenge_method"}


def _public_https(url: Any, what: str) -> str:
    """An https address on the public internet - never this server's own network (the server calls the token URL)."""
    import ipaddress
    import socket
    from urllib.parse import urlsplit

    if not isinstance(url, str) or not url.strip() or len(url) > 500:
        raise ServiceError(f"Give the service's {what} (an https:// address).", 422)
    parsed = urlsplit(url.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ServiceError(f"The {what} must be a plain https:// address (no user name, password or #part).", 422)
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(parsed.hostname, parsed.port or 443,
                                                               type=socket.SOCK_STREAM)}
    except socket.gaierror as error:
        raise ServiceError(f"The {what} host '{parsed.hostname}' could not be found.", 422) from error
    if not addresses or any(not ipaddress.ip_address(a.split("%", 1)[0]).is_global for a in addresses):
        raise ServiceError(f"The {what} must be on a public address, not a private or local network.", 422)
    return url.strip()


def custom_oauth_config(raw: Any) -> dict[str, Any]:
    """The "OAuth2 API" settings for any service, checked: public https addresses, plain scopes and extra fields."""
    if not isinstance(raw, dict):
        raise ServiceError("Give the service's OAuth2 settings.", 422)
    client_id = str(raw.get("client_id") or "").strip()
    client_secret = str(raw.get("client_secret") or "").strip()
    if not client_id or len(client_id) > 500 or len(client_secret) > 1000:
        raise ServiceError("Give the client ID from the service's app settings (and its client secret, if it has one).",
                           422)
    scopes = raw.get("scopes") or []
    if isinstance(scopes, str):
        scopes = scopes.replace(",", " ").split()
    if not isinstance(scopes, list) or len(scopes) > 50 or any(
            not isinstance(s, str) or not s or len(s) > 200 or any(c.isspace() for c in s) for s in scopes):
        raise ServiceError("Scopes are up to 50 words without spaces, e.g. 'read_user offline_access'.", 422)
    extra = raw.get("extra") or {}
    if not isinstance(extra, dict) or len(extra) > 10 or any(
            not isinstance(k, str) or not k.replace("_", "").isalnum() or k in _RESERVED_PARAMS
            or not isinstance(v, str) or len(v) > 200 for k, v in extra.items()):
        raise ServiceError("Extra sign-in fields are up to 10 simple name: value pairs (not client_id, scope, state ...).",
                           422)
    client_auth = raw.get("client_auth") or "body"
    if client_auth not in CLIENT_AUTH:
        raise ServiceError("client_auth is 'body' or 'basic'.", 422)
    if not client_secret and raw.get("pkce") is False:
        raise ServiceError("Without a client secret the sign-in needs PKCE.", 422)
    return {"authorize_url": _public_https(raw.get("authorize_url"), "authorization URL"),
            "token_url": _public_https(raw.get("token_url"), "token URL"),
            "client_id": client_id, "client_secret": client_secret, "scopes": scopes, "extra": dict(extra),
            "pkce": raw.get("pkce") is not False, "client_auth": client_auth}


def _client(provider: str, custom: dict[str, Any] | None = None) -> tuple[dict[str, Any], str, str]:
    if provider == CUSTOM_PROVIDER:
        if not custom:
            raise ServiceError("The OAuth2 settings of this service are missing. Connect it again.", 422)
        return ({"authorize_url": custom["authorize_url"], "token_url": custom["token_url"],
                 "default_scopes": custom["scopes"], "extra": custom.get("extra") or {}},
                custom["client_id"], custom.get("client_secret") or "")
    if provider not in OAUTH_PROVIDERS:
        raise ServiceError(f"Unknown OAuth provider '{provider}'.", 422)
    settings = get_settings()
    client_id = getattr(settings, f"oauth_{provider}_client_id")
    client_secret = getattr(settings, f"oauth_{provider}_client_secret")
    if not client_id or not client_secret:
        raise ServiceError(f"OAuth for {provider} is not configured (set OAUTH_{provider.upper()}_CLIENT_ID/SECRET).", 503)
    return OAUTH_PROVIDERS[provider], client_id, client_secret


def _redirect_uri() -> str:
    return f"{get_settings().public_base_url.rstrip('/')}/credentials/oauth/callback"


def start_oauth_flow(
    db: Session,
    user_id: int | None,
    *,
    provider: str,
    credential_name: str,
    workspace_id: int | None = None,
    scopes: list[str] | None = None,
    custom: dict[str, Any] | None = None,
) -> str:
    """Build the provider's authorize URL with a random state and a PKCE (S256) challenge.
    `custom` ("OAuth2 API"): the service's own settings, already checked by custom_oauth_config."""
    check_access(db, user_id, workspace_id, "editor")
    config, client_id, _ = _client(provider, custom)
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    db.add(OAuthStateRecord(
        state=state,
        provider=provider,
        credential_name=credential_name,
        workspace_id=workspace_id,
        user_id=user_id,
        encrypted_verifier=encrypt_value(verifier),
        encrypted_config=encrypt_value(json.dumps(custom)) if custom else None,
        redirect_uri=_redirect_uri(),
        expires_at=now_utc() + timedelta(minutes=10),
    ))
    db.commit()
    params = {
        "client_id": client_id,
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": " ".join(scopes or config["default_scopes"]),
        "state": state,
        **({"code_challenge": challenge, "code_challenge_method": "S256"} if (custom or {}).get("pkce", True) else {}),
        **config["extra"],
    }
    return f"{config['authorize_url']}?{urlencode(params)}"


async def _token_request(provider: str, form: dict[str, str], custom: dict[str, Any] | None = None) -> dict[str, Any]:
    config, client_id, client_secret = _client(provider, custom)
    headers = {"Accept": "application/json"}
    body = dict(form)
    if custom:
        _public_https(custom["token_url"], "token URL")   # checked again right before the call (DNS can change)
    if custom and custom.get("client_auth") == "basic" and client_secret:
        from urllib.parse import quote

        pair = f"{quote(client_id, safe='')}:{quote(client_secret, safe='')}".encode()
        headers["Authorization"] = "Basic " + base64.b64encode(pair).decode()
    else:
        body.update({"client_id": client_id, **({"client_secret": client_secret} if client_secret else {})})
    async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
        response = await client.post(config["token_url"], data=body, headers=headers)
    try:
        payload = response.json()
    except ValueError:   # some services answer as a form ("access_token=...&token_type=bearer")
        from urllib.parse import parse_qsl

        payload = dict(parse_qsl(response.text[:10_000])) if response.status_code < 400 else {}
    if not isinstance(payload, dict):
        payload = {}
    label = "The service" if provider == CUSTOM_PROVIDER else provider
    if response.status_code >= 400 or "error" in payload or payload.get("ok") is False:
        raise ServiceError(f"{label} token exchange failed: {str(payload.get('error', response.status_code))[:200]}", 502)
    if not (payload.get("access_token") or (payload.get("authed_user") or {}).get("access_token")):
        raise ServiceError(f"{label} answered without an access token.", 502)
    return payload


def _token_data(provider: str, payload: dict[str, Any], previous: dict[str, Any] | None = None) -> dict[str, Any]:
    data = dict(previous or {})
    data.update({
        "provider": provider,
        "access_token": payload.get("access_token") or (payload.get("authed_user") or {}).get("access_token"),
        "token_type": payload.get("token_type", "bearer"),
        "scope": payload.get("scope", data.get("scope", "")),
    })
    if payload.get("refresh_token"):
        data["refresh_token"] = payload["refresh_token"]
    if payload.get("expires_in"):
        data["expires_at"] = (now_utc() + timedelta(seconds=int(payload["expires_in"]))).isoformat()
    return data


async def handle_oauth_callback(db: Session, *, state: str, code: str) -> CredentialRecord:
    """Exchange the authorization code for tokens and store them as an oauth2 credential."""
    pending = db.scalar(select(OAuthStateRecord).where(OAuthStateRecord.state == state))
    if pending is None or as_utc(pending.expires_at) < now_utc():
        raise ServiceError("OAuth state is invalid or expired. Start the connection again.", 400)
    verifier = decrypt_value(pending.encrypted_verifier)
    custom = json.loads(decrypt_value(pending.encrypted_config)) if pending.encrypted_config else None
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": pending.redirect_uri}
    if (custom or {}).get("pkce", True):
        form["code_verifier"] = verifier
    payload = await _token_request(pending.provider, form, custom)
    data = _token_data(pending.provider, payload)
    if custom:   # what a refresh needs later (the whole credential is encrypted)
        data["custom"] = {k: custom[k] for k in ("token_url", "client_id", "client_secret", "client_auth", "pkce")}
        data["custom"].update(authorize_url=custom["authorize_url"], scopes=custom["scopes"], extra=custom.get("extra") or {})
    record = CredentialRecord(
        workspace_id=pending.workspace_id,
        name=pending.credential_name,
        type="oauth2",
        encrypted_data=encrypt_value(json.dumps(data)),
    )
    db.add(record)
    db.delete(pending)
    db.commit()
    db.refresh(record)
    return record


async def refresh_oauth_token(db: Session, credential_id: int) -> CredentialRecord:
    """Use the stored refresh token to get a new access token and update the credential."""
    record = load_credential(db, credential_id)
    if record.type != "oauth2":
        raise ServiceError("Only oauth2 credentials can be refreshed.", 422)
    data = json.loads(decrypt_value(record.encrypted_data))
    if not data.get("refresh_token"):
        raise ServiceError("This credential has no refresh token.", 422)
    payload = await _token_request(data["provider"], {"grant_type": "refresh_token", "refresh_token": data["refresh_token"]},
                                   data.get("custom"))
    record.encrypted_data = encrypt_value(json.dumps(_token_data(data["provider"], payload, data)))
    record.secret_changed_at = now_utc()   # a refreshed token is a rotated secret
    db.commit()
    db.refresh(record)
    return record


def oauth_token_needs_refresh(data: dict[str, Any], leeway_seconds: int = 60) -> bool:
    expires_at = data.get("expires_at")
    if not expires_at or not data.get("refresh_token"):
        return False
    from datetime import datetime

    return datetime.fromisoformat(expires_at) <= now_utc() + timedelta(seconds=leeway_seconds)


# ------------------------------------------------------------- AI models for a saved key (model dropdown)

# Keep in step with DEFAULT_LLM_ALLOWED_HOSTS in apps/worker/activities.py: only these hosts (plus LLM_ALLOWED_HOSTS)
# are asked for their model list, so a saved key can never be used to call an arbitrary address from the API.
MODEL_LIST_HOSTS = ("api.openai.com", "api.anthropic.com", "api.groq.com", "openrouter.ai",
                    "generativelanguage.googleapis.com", "api.mistral.ai", "*.openai.azure.com")
_PROVIDER_URLS = (("groq", "https://api.groq.com/openai/v1"), ("anthropic", "https://api.anthropic.com/v1"),
                  ("claude", "https://api.anthropic.com/v1"), ("openrouter", "https://openrouter.ai/api/v1"),
                  ("mistral", "https://api.mistral.ai/v1"), ("openai", "https://api.openai.com/v1"))
# models that cannot chat (speech, safety classifiers, embeddings) are left out of the dropdown
_NOT_CHAT = ("whisper", "tts", "guard", "embed", "moderation", "dall-e", "playai", "orpheus", "safeguard")
_MODEL_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
_MODEL_CACHE_SECONDS = 600


def _allowed_model_host(url: str) -> bool:
    from urllib.parse import urlparse

    host = (urlparse(url).hostname or "").lower()
    patterns = list(MODEL_LIST_HOSTS) + [h.strip().lower() for h in os.getenv("LLM_ALLOWED_HOSTS", "").split(",") if h.strip()]
    return any(host.endswith(p[1:]) if p.startswith("*.") else host == p for p in patterns)


async def list_models_for_credential(db: Session, user_id: int | None, credential_id: int) -> dict[str, Any]:
    """The chat models a saved AI key can use, asked live from its provider (cached 10 minutes).

    Never fails loudly: when the provider can't be asked, the answer says why and the editor falls back to typing.
    """
    import time

    record = load_credential(db, credential_id)
    check_access(db, user_id, record.workspace_id, "viewer")
    cached = _MODEL_CACHE.get(credential_id)
    if cached and time.monotonic() - cached[0] < _MODEL_CACHE_SECONDS:
        return cached[1]
    data = json.loads(decrypt_value(record.encrypted_data))
    secret = data.get("api_key") or data.get("token") or data.get("access_token") or data.get("value")
    base = str(data.get("base_url") or "").strip().rstrip("/")
    if not base:
        hint = f"{record.name} {data.get('provider') or ''}".lower()
        base = next((url for word, url in _PROVIDER_URLS if word in hint), "")
        if not base and str(secret or "").startswith("gsk_"):        # a Groq key, whatever it was named
            base = "https://api.groq.com/openai/v1"
        elif not base and str(secret or "").startswith("sk-ant-"):   # an Anthropic key
            base = "https://api.anthropic.com/v1"
    if not secret or not base:
        return {"models": [], "error": "Can't tell which AI provider this key is for. Type the model name instead."}
    if not _allowed_model_host(base):
        return {"models": [], "error": "This key's server is not on the allowed list, so its models can't be listed."}
    anthropic = "anthropic.com" in base
    headers = ({"x-api-key": str(secret), "anthropic-version": "2023-06-01"} if anthropic
               else {"Authorization": f"Bearer {secret}"})
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"{base}/models", headers=headers)
    except httpx.HTTPError:
        return {"models": [], "error": "The AI provider did not answer. Type the model name instead."}
    if response.status_code != 200:
        return {"models": [], "error": f"The AI provider refused the request ({response.status_code}). Check the key."}
    items = (response.json() or {}).get("data") or []
    models = sorted({str(m.get("id")) for m in items
                     if isinstance(m, dict) and m.get("id") and m.get("active") is not False
                     and not any(word in str(m.get("id")).lower() for word in _NOT_CHAT)})
    answer = {"models": models, "provider": base.split("//")[-1].split("/")[0]}
    _MODEL_CACHE[credential_id] = (time.monotonic(), answer)
    return answer
