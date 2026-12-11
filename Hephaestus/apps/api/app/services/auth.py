"""Cluster 1 - Authentication & login (Postgres).

Passwords are hashed with scrypt (stdlib, memory-hard). Session tokens and API
keys are random secrets; only their SHA-256 hashes are stored, so a database
leak does not leak usable tokens.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ApiKeyRecord, AuthTokenRecord, SessionRecord, UserRecord
from .common import Conflict, ServiceError, as_utc, now_utc
from .passwords import check_password

_SCRYPT_N, _SCRYPT_R, _SCRYPT_P, _SCRYPT_LEN = 2**14, 8, 1, 64
API_KEY_PREFIX = "af_"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalise_email(email: str) -> str:
    return email.strip().lower()


# ----------------------------------------------------------------- passwords


def hash_password(password: str) -> str:
    """One-way scrypt hash: ``scrypt$n$r$p$salt$hash``. The plain password is never stored."""
    if len(password) < 8:
        raise ServiceError("Password must be at least 8 characters.", 422)
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_LEN)
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, password_hash: str) -> bool:
    """Re-hash the typed password with the stored salt/params and compare in constant time."""
    try:
        scheme, n, r, p, salt, expected = password_hash.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode("utf-8"), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), dklen=len(_unb64(expected))
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, _unb64(expected))


# A real hash used to keep login timing constant when the email does not exist.
_DUMMY_HASH = hash_password("timing-equaliser-password")


# --------------------------------------------------------------------- users


def find_user_by_email(db: Session, email: str) -> UserRecord | None:
    return db.scalar(select(UserRecord).where(func.lower(UserRecord.email) == _normalise_email(email)))


def find_user_by_id(db: Session, user_id: int) -> UserRecord | None:
    return db.get(UserRecord, user_id)


def create_user(db: Session, email: str, password: str, name: str = "", *, verified: bool = True,
                personal_workspace: bool = True) -> UserRecord:
    """Insert a user with a hashed password. Fails if the email already exists.

    Also creates a personal workspace so the user can start building immediately.
    """
    email = _normalise_email(email)
    if "@" not in email or len(email) > 320:
        raise ServiceError("A valid email address is required.", 422)
    if find_user_by_email(db, email):
        raise Conflict("An account with this email already exists.")
    password = check_password(password, email)
    user = UserRecord(email=email, password_hash=hash_password(password), name=name.strip(),
                      email_verified_at=now_utc() if verified else None, password_changed_at=now_utc())
    db.add(user)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise Conflict("An account with this email already exists.") from error

    from .authz import create_workspace  # local import avoids a cycle

    if personal_workspace:  # invited people join the inviter's workspace instead (and are not builders by default)
        create_workspace(db, owner=user, name=f"{name.strip() or email.split('@')[0]}'s workspace", commit=False)
    db.commit()
    db.refresh(user)
    return user


@dataclass
class LoginResult:
    success: bool
    user: UserRecord | None = None
    reason: str = ""


def check_login(db: Session, email: str, password: str) -> LoginResult:
    """Main login check: look the user up, verify the password, return success/fail.

    The failure reason shown to clients is deliberately generic.
    """
    user = find_user_by_email(db, email)
    if user is None:
        verify_password(password, _DUMMY_HASH)  # equalise timing
        return LoginResult(False, reason="Invalid email or password.")
    if not verify_password(password, user.password_hash):
        return LoginResult(False, reason="Invalid email or password.")
    if not user.is_active:
        return LoginResult(False, reason="This account is disabled.")
    if user.email_verified_at is None:  # only said to someone who already knows the password
        return LoginResult(False, reason="Confirm your email address first: open the link we sent you.")
    return LoginResult(True, user=user)


# ------------------------------------------------------------------ sessions


def create_session(db: Session, user_id: int, user_agent: str = "", ip_address: str = "") -> tuple[str, SessionRecord]:
    """Generate a random session token, store its hash with an expiry, return the raw token."""
    token = secrets.token_urlsafe(32)
    record = SessionRecord(
        user_id=user_id,
        token_hash=_sha256(token),
        expires_at=now_utc() + timedelta(hours=get_settings().session_ttl_hours),
        user_agent=user_agent[:300],
        ip_address=ip_address[:64],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return token, record


def validate_session(db: Session, token: str | None) -> int | None:
    """Return the user id for a live (existing, unexpired, unrevoked) session token."""
    if not token:
        return None
    record = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == _sha256(token)))
    if record is None or record.revoked_at is not None or as_utc(record.expires_at) <= now_utc():
        return None
    return record.user_id


def revoke_session(db: Session, token: str) -> bool:
    """Logout: mark this session token as dead."""
    result = db.execute(
        update(SessionRecord)
        .where(SessionRecord.token_hash == _sha256(token), SessionRecord.revoked_at.is_(None))
        .values(revoked_at=now_utc())
    )
    db.commit()
    return result.rowcount > 0


def revoke_all_sessions_for_user(db: Session, user_id: int) -> int:
    """Kill every active session (password change / compromised account)."""
    result = db.execute(
        update(SessionRecord)
        .where(SessionRecord.user_id == user_id, SessionRecord.revoked_at.is_(None))
        .values(revoked_at=now_utc())
    )
    db.commit()
    return result.rowcount


def cleanup_expired_sessions(db: Session) -> int:
    """Background job: delete expired or revoked session rows."""
    result = db.execute(
        delete(SessionRecord).where((SessionRecord.expires_at < now_utc()) | SessionRecord.revoked_at.is_not(None))
    )
    db.commit()
    return result.rowcount


# ------------------------------------------------------------------ API keys


API_KEY_SCOPES = ("full", "run", "read")   # run / read: MCP only (least privilege)


def create_api_key(db: Session, user_id: int, label: str = "", *, scope: str = "full",
                   workspace_id: int | None = None) -> tuple[str, ApiKeyRecord]:
    """Generate an API key; store only its hash. The raw key is returned once. A "run" / "read" key works only on
    the MCP endpoint; with workspace_id only for that workspace (the person must be a member)."""
    from .authz import list_workspaces_for_user
    from .common import ServiceError

    if scope not in API_KEY_SCOPES:
        raise ServiceError("scope is 'full', 'run' (run exposed workflows) or 'read' (read-only look-ups).", 422)
    if workspace_id is not None and workspace_id not in {w.id for w, _ in list_workspaces_for_user(db, user_id)}:
        raise ServiceError("You can only limit a key to a workspace you are a member of.", 403)
    raw = API_KEY_PREFIX + secrets.token_urlsafe(32)
    record = ApiKeyRecord(user_id=user_id, label=label[:200], prefix=raw[:10], key_hash=_sha256(raw), scope=scope,
                          workspace_id=workspace_id)
    db.add(record)
    db.commit()
    db.refresh(record)
    return raw, record


def validate_api_key(db: Session, raw_key: str | None) -> int | None:
    """Hash the presented key and return the owning user id if the key is active."""
    if not raw_key or not raw_key.startswith(API_KEY_PREFIX):
        return None
    record = db.scalar(select(ApiKeyRecord).where(ApiKeyRecord.key_hash == _sha256(raw_key)))
    if record is None or record.revoked_at is not None:
        return None
    record.last_used_at = now_utc()
    db.commit()
    return record.user_id


def revoke_api_key(db: Session, user_id: int, key_id: int) -> bool:
    record = db.get(ApiKeyRecord, key_id)
    if record is None or record.user_id != user_id:
        return False
    record.revoked_at = record.revoked_at or now_utc()
    db.commit()
    return True


def list_api_keys(db: Session, user_id: int) -> list[ApiKeyRecord]:
    return list(db.scalars(select(ApiKeyRecord).where(ApiKeyRecord.user_id == user_id).order_by(ApiKeyRecord.id)))


def api_key_limits(db: Session, raw_key: str | None) -> tuple[str, int | None]:
    """(scope, workspace_id) of an API key - ("full", None) for an unlimited one."""
    if not raw_key or not raw_key.startswith(API_KEY_PREFIX):
        return "full", None
    record = db.scalar(select(ApiKeyRecord).where(ApiKeyRecord.key_hash == _sha256(raw_key)))
    return (record.scope or "full", record.workspace_id) if record else ("full", None)


def get_user_by_api_key(db: Session, raw_key: str | None) -> UserRecord | None:
    user_id = validate_api_key(db, raw_key)
    user = find_user_by_id(db, user_id) if user_id else None
    return user if user and user.is_active else None


# ------------------------------------------------------------------ email domains (PRD I-18, I-19)


def email_domain(email: str) -> str:
    return _normalise_email(email).rsplit("@", 1)[-1]


def domain_in(email: str, domains_csv: str) -> bool:
    """True when the email's domain is listed ("*" = any). Sub-domains must be listed on their own."""
    domains = {d.strip().lower().lstrip("@") for d in domains_csv.split(",") if d.strip()}
    return "*" in domains or email_domain(email) in domains


def email_allowed(email: str) -> bool:
    """ALLOWED_EMAIL_DOMAINS: who may be invited or join at all; empty = any domain."""
    allowed = get_settings().allowed_email_domains
    return not allowed.strip() or domain_in(email, allowed)


# ------------------------------------------------------------------ one-time email links (PRD I-21)

RESET_PASSWORD = "reset_password"
VERIFY_EMAIL = "verify_email"


def issue_token(db: Session, user: UserRecord, purpose: str, ttl: timedelta) -> str:
    """Create a single-use link token; only its hash is stored, and older open tokens of the same purpose stop
    working ("only the most recent link is valid"). Returns the raw token for the email."""
    db.execute(update(AuthTokenRecord)
               .where(AuthTokenRecord.user_id == user.id, AuthTokenRecord.purpose == purpose,
                      AuthTokenRecord.used_at.is_(None))
               .values(used_at=now_utc()))
    token = secrets.token_urlsafe(32)  # 32 random bytes from the OS generator
    db.add(AuthTokenRecord(user_id=user.id, purpose=purpose, token_hash=_sha256(token), expires_at=now_utc() + ttl))
    db.commit()
    return token


def consume_token(db: Session, token: str, purpose: str) -> UserRecord:
    """Use a link token once. Unknown, used, expired or wrong-purpose tokens all get the same answer."""
    invalid = ServiceError("This link is invalid or has expired. Ask for a new one.", 400)
    if not token or len(token) > 200:
        raise invalid
    record = db.scalar(select(AuthTokenRecord).where(AuthTokenRecord.token_hash == _sha256(token)))
    if (record is None or record.purpose != purpose or record.used_at is not None
            or as_utc(record.expires_at) <= now_utc()):
        raise invalid
    user = db.get(UserRecord, record.user_id)
    if user is None or not user.is_active:
        raise invalid
    record.used_at = now_utc()
    db.commit()
    return user


def set_password(db: Session, user: UserRecord, new_password: str) -> None:
    """Change the password after checking the rules; ends every session and every open reset link."""
    new_password = check_password(new_password, user.email)
    user.password_hash = hash_password(new_password)
    user.password_changed_at = now_utc()
    db.execute(update(AuthTokenRecord)
               .where(AuthTokenRecord.user_id == user.id, AuthTokenRecord.purpose == RESET_PASSWORD,
                      AuthTokenRecord.used_at.is_(None))
               .values(used_at=now_utc()))
    db.commit()
    revoke_all_sessions_for_user(db, user.id)
