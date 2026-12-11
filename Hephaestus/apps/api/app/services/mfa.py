"""Two-step sign-in (platform gap 7): authenticator-app codes (TOTP, RFC 6238) plus one-time recovery codes.

  * Set up: a new secret is kept as PENDING (encrypted) until the person types a correct code from their app; only then
    is MFA on. They get 10 recovery codes ONCE (only their hashes are stored).
  * Sign in: a correct password no longer gives a session when MFA is on - it gives a short-lived, opaque "mfa_token"
    (5 minutes); the session comes from /auth/login/mfa with a current code or an unused recovery code.
  * A code works once: the time step of the last accepted code is remembered, so a code seen over someone's shoulder
    can't be replayed in the same 30 seconds.
  * Turning MFA off needs the password AND a current code.
Standard library only (hmac/base32) - no extra package.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
from urllib.parse import quote

from sqlalchemy.orm import Session

from ..models import UserRecord
from .common import ServiceError, now_utc
from .credentials import decrypt_value, encrypt_value

ISSUER = "Hephaestus"
STEP = 30
DIGITS = 6
WINDOW = 1                 # accept the previous / next 30-second code too (phone clocks drift)
MFA_TOKEN_SECONDS = 300
RECOVERY_CODES = 10


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _code(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10 ** DIGITS).zfill(DIGITS)


def code_at(secret: str, when: float | None = None) -> str:
    return _code(secret, int((when if when is not None else time.time()) // STEP))


def matching_step(secret: str, code: str, when: float | None = None) -> int | None:
    """The time step a code belongs to (within the window), or None."""
    code = "".join(ch for ch in str(code or "") if ch.isdigit())
    if len(code) != DIGITS:
        return None
    now_step = int((when if when is not None else time.time()) // STEP)
    for step in range(now_step - WINDOW, now_step + WINDOW + 1):
        if hmac.compare_digest(_code(secret, step), code):
            return step
    return None


def otpauth_uri(secret: str, email: str) -> str:
    label = quote(f"{ISSUER}:{email}", safe=":@")   # the common "Issuer:account" label every app reads
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}&algorithm=SHA1&digits={DIGITS}&period={STEP}"


def _hash(code: str) -> str:
    return hashlib.sha256(code.replace("-", "").strip().lower().encode()).hexdigest()


# ------------------------------------------------------------------ set up / turn off

def start_setup(db: Session, user: UserRecord) -> dict[str, str]:
    if user.mfa_enabled_at:
        raise ServiceError("Two-step sign-in is already on. Turn it off first to use a new phone.", 409)
    secret = new_secret()
    user.mfa_pending_secret = encrypt_value(secret)
    db.commit()
    return {"secret": secret, "otpauth_uri": otpauth_uri(secret, user.email)}


def enable(db: Session, user: UserRecord, code: str) -> list[str]:
    if user.mfa_enabled_at:
        raise ServiceError("Two-step sign-in is already on.", 409)
    if not user.mfa_pending_secret:
        raise ServiceError("Start the set-up first.", 409)
    secret = decrypt_value(user.mfa_pending_secret)
    step = matching_step(secret, code)
    if step is None:
        raise ServiceError("That code is not right. Check the phone's time is correct and type the current code.", 400)
    codes = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}" for _ in range(RECOVERY_CODES)]
    user.mfa_secret, user.mfa_pending_secret = user.mfa_pending_secret, None
    user.mfa_enabled_at, user.mfa_last_step = now_utc(), step
    user.mfa_recovery = [_hash(c) for c in codes]
    db.commit()
    return codes


def disable(db: Session, user: UserRecord, code: str) -> None:
    if not user.mfa_enabled_at:
        raise ServiceError("Two-step sign-in is not on.", 409)
    if not check_code(db, user, code):
        raise ServiceError("That code is not right.", 400)
    user.mfa_secret = user.mfa_pending_secret = None
    user.mfa_enabled_at, user.mfa_recovery, user.mfa_last_step = None, None, None
    db.commit()


# ------------------------------------------------------------------ sign in

def check_code(db: Session, user: UserRecord, code: str) -> str | None:
    """'totp' or 'recovery' when the code is accepted (each works once), else None."""
    secret = decrypt_value(user.mfa_secret) if user.mfa_secret else None
    if secret:
        step = matching_step(secret, code)
        if step is not None and (user.mfa_last_step is None or step > user.mfa_last_step):
            user.mfa_last_step = step
            db.commit()
            return "totp"
    hashed = _hash(str(code or ""))
    remaining = list(user.mfa_recovery or [])
    if hashed in remaining:
        remaining.remove(hashed)
        user.mfa_recovery = remaining
        db.commit()
        return "recovery"
    return None


def issue_token(user: UserRecord) -> str:
    """After a correct password: proof of the first step only (opaque, 5 minutes)."""
    return encrypt_value(json.dumps({"mfa_user": user.id, "exp": int(time.time()) + MFA_TOKEN_SECONDS,
                                     "n": secrets.token_hex(8)}))


def user_from_token(db: Session, token: str) -> UserRecord:
    try:
        data = json.loads(decrypt_value(token))
    except (ServiceError, ValueError, TypeError) as error:
        raise ServiceError("Sign in again (the sign-in step has expired).", 401) from error
    if not isinstance(data, dict) or int(data.get("exp") or 0) < time.time() or "mfa_user" not in data:
        raise ServiceError("Sign in again (the sign-in step has expired).", 401)
    user = db.get(UserRecord, int(data["mfa_user"]))
    if user is None or not user.is_active or not user.mfa_enabled_at:
        raise ServiceError("Sign in again.", 401)
    return user
