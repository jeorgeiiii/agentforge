from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..config import get_settings
from ..deps import get_current_user, get_db, session_token_from_request
from ..models import UserRecord
from starlette.concurrency import run_in_threadpool

from ..rate_limiter import client_ip, enforce_limit, rate_limit
from ..schemas import (ApiKeyCreate, ApiKeyCreated, ApiKeyRead, ChangePasswordRequest, ForgotPasswordRequest, LoginRequest,
                       LoginResponse, ResetPasswordRequest, SignupRequest, UserRead, VerifyEmailRequest)
from ..services import auth, mailer, sso
from ..services.audit import audit
from ..services.common import ServiceError

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return client_ip(request)


def _set_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )


def _refuse_if_sso_required(db: Session, email: str) -> None:
    """SSO step 2 (paused): if this email's company requires company login, passwords are refused.
    Does nothing while SSO_ENABLED=false - then everyone signs in with email + password."""
    blocked_by = sso.password_login_blocked(db, email)
    if blocked_by:
        raise ServiceError(f"Your company requires signing in with {blocked_by}.", 403)


def _login_response(db: Session, request: Request, response: Response, user: UserRecord) -> LoginResponse:
    token, session = auth.create_session(db, user.id, request.headers.get("user-agent", ""), _client_ip(request))
    _set_cookie(response, token)
    return LoginResponse(user=UserRead.model_validate(user), token=token, expires_at=session.expires_at)


SIGNUP_SENT = "Check your email: we sent a link to confirm your address."
RESET_SENT = "If an account exists for that email, we have sent a link to reset the password."


def _app_link(path: str, token: str) -> str:
    """Links in emails come from PUBLIC_APP_URL, never from the request's Host header (OWASP)."""
    return f"{get_settings().public_app_url.rstrip('/')}{path}?token={token}"


@router.post("/signup", response_model=LoginResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit(max_requests=5, window_seconds=60, strict=True))])
def signup(payload: SignupRequest, request: Request, response: Response, background: BackgroundTasks,
           db: Session = Depends(get_db)):
    """Self sign-up (PRD I-18): only for SIGNUP_ALLOWED_DOMAINS; everyone else is invited by an admin.

    With EMAIL_VERIFICATION_REQUIRED=true (the default) the answer is the same whether or not the address already
    has an account (I-24), and the account works only after the emailed link is opened.
    """
    settings = get_settings()
    if not auth.domain_in(payload.email, settings.signup_allowed_domains) or not auth.email_allowed(payload.email):
        raise ServiceError("Self sign-up is not available for this email address. Ask your administrator to invite you.", 403)
    _refuse_if_sso_required(db, payload.email)
    if not settings.email_verification_required:  # development and tests: sign up and sign in at once
        user = auth.create_user(db, payload.email, payload.password, payload.name)
        audit(request, db, "auth.signup", user=user, resource_type="user", resource_id=user.id)
        return _login_response(db, request, response, user)

    existing = auth.find_user_by_email(db, payload.email)
    if existing is not None:
        background.add_task(mailer.send_email, existing.email, "Someone tried to sign up with your email",
                            "Someone tried to create an Hephaestus account with this email address, which already "
                            "has one.\n\nIf it was you, sign in, or use \"Forgot password?\" on the sign-in page.\n"
                            "If it was not you, you can ignore this email.")
        audit(request, db, "auth.signup_existing", resource_type="user", resource_id=existing.id, outcome="denied")
        return JSONResponse(status_code=202, content={"detail": SIGNUP_SENT})
    user = auth.create_user(db, payload.email, payload.password, payload.name, verified=False)
    token = auth.issue_token(db, user, auth.VERIFY_EMAIL, timedelta(hours=settings.email_verification_ttl_hours))
    background.add_task(mailer.send_email, user.email, "Confirm your email address",
                        f"Open this link to confirm your email and finish creating your Hephaestus account "
                        f"(valid {settings.email_verification_ttl_hours} hours):\n{_app_link('/verify-email', token)}\n\n"
                        "If you did not sign up, you can ignore this email.")
    audit(request, db, "auth.signup", user=user, resource_type="user", resource_id=user.id,
          details={"verification": "sent"})
    return JSONResponse(status_code=202, content={"detail": SIGNUP_SENT})


@router.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT,
             dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60, strict=True))])
def verify_email(payload: VerifyEmailRequest, request: Request, db: Session = Depends(get_db)):
    user = auth.consume_token(db, payload.token, auth.VERIFY_EMAIL)
    if user.email_verified_at is None:
        from ..services.common import now_utc
        user.email_verified_at = now_utc()
        db.commit()
    audit(request, db, "auth.email_verified", user=user, resource_type="user", resource_id=user.id)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED,
             dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60, strict=True))])
async def forgot_password(payload: ForgotPasswordRequest, request: Request, background: BackgroundTasks,
                          db: Session = Depends(get_db)):
    """PRD I-21 (OWASP Forgot Password Cheat Sheet): one answer for every email, sent in the background so the
    timing does not tell whether an account exists; rate-limited per email so no one can flood an inbox."""
    email = payload.email.strip().lower()
    await enforce_limit(f"reset:{email}", "forgot_password", max_requests=3, window_seconds=900, strict=True)
    user = auth.find_user_by_email(db, email)
    blocked_by = sso.password_login_blocked(db, email)
    if user is not None and user.is_active and not blocked_by:
        minutes = get_settings().password_reset_ttl_minutes
        token = auth.issue_token(db, user, auth.RESET_PASSWORD, timedelta(minutes=minutes))
        background.add_task(mailer.send_email, user.email, "Reset your Hephaestus password",
                            f"Someone asked to reset the password for this account. Open this link to choose a new "
                            f"password (it works once, for {minutes} minutes):\n{_app_link('/reset-password', token)}\n\n"
                            "If you did not ask, ignore this email: your password stays the same.")
        audit(request, db, "auth.password_reset_requested", user=user, resource_type="user", resource_id=user.id)
    else:
        audit(request, db, "auth.password_reset_requested", resource_type="user", outcome="denied",
              details={"email": email[:320], "reason": "sso" if blocked_by else "no active account"})
    return {"detail": RESET_SENT}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT,
             dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60, strict=True))])
def reset_password(payload: ResetPasswordRequest, request: Request, background: BackgroundTasks,
                   db: Session = Depends(get_db)):
    """Use the emailed link once. Every session ends and the person signs in again (no automatic login)."""
    user = auth.consume_token(db, payload.token, auth.RESET_PASSWORD)
    auth.set_password(db, user, payload.password)
    if user.email_verified_at is None:  # the link proved the address
        from ..services.common import now_utc
        user.email_verified_at = now_utc()
        db.commit()
    background.add_task(mailer.send_email, user.email, "Your Hephaestus password was changed",
                        "The password for this account was just reset, and every signed-in device was signed out.\n\n"
                        "If this was not you, contact your administrator now.")
    audit(request, db, "auth.password_reset", user=user, resource_type="user", resource_id=user.id)


@router.post("/change-password")
async def change_password(payload: ChangePasswordRequest, request: Request, response: Response,
                          background: BackgroundTasks, user: UserRecord = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    """PRD I-22: needs the current password; signs out every other session and keeps this one signed in."""
    await enforce_limit(f"user:{user.id}", "change_password", max_requests=5, window_seconds=300, strict=True)
    if not await run_in_threadpool(auth.verify_password, payload.current_password, user.password_hash):
        audit(request, db, "auth.password_change_failed", user=user, resource_type="user", resource_id=user.id,
              outcome="denied")
        raise ServiceError("The current password is not correct.", 400)
    auth.set_password(db, user, payload.new_password)
    background.add_task(mailer.send_email, user.email, "Your Hephaestus password was changed",
                        "The password for this account was changed and other devices were signed out.\n\n"
                        "If this was not you, reset your password now and contact your administrator.")
    audit(request, db, "auth.password_changed", user=user, resource_type="user", resource_id=user.id)
    return _login_response(db, request, response, user)


@router.post("/login", response_model=LoginResponse,
             dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60, strict=True))])
async def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    # Per-account limit too: stops slow password guessing spread over many IPs.
    await enforce_limit(f"email:{payload.email.strip().lower()}", "login", max_requests=10, window_seconds=300, strict=True)
    _refuse_if_sso_required(db, payload.email)
    result = await run_in_threadpool(auth.check_login, db, payload.email, payload.password)  # scrypt is CPU-bound
    if not result.success or result.user is None:
        # failed logins are security-relevant: record the attempted email (never the password)
        audit(request, db, "auth.login_failed", resource_type="user", outcome="denied",
              details={"email": payload.email.strip().lower()[:320]})
        raise ServiceError(result.reason, 401)
    if result.user.mfa_enabled_at:   # two-step sign-in: the password alone gives no session (platform gap 7)
        from ..services import mfa

        audit(request, db, "auth.login_password_ok", user=result.user, resource_type="user", resource_id=result.user.id,
              details={"mfa": "required"})
        return LoginResponse(mfa_required=True, mfa_token=mfa.issue_token(result.user))
    audit(request, db, "auth.login", user=result.user, resource_type="user", resource_id=result.user.id)
    return _login_response(db, request, response, result.user)


@router.post("/login/mfa", response_model=LoginResponse,
             dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60, strict=True))])
async def login_mfa(request: Request, response: Response, payload: dict = Body(...), db: Session = Depends(get_db)):
    """Second step: {"mfa_token", "code"} - a code from the authenticator app, or an unused recovery code."""
    from ..services import mfa

    user = mfa.user_from_token(db, str(payload.get("mfa_token") or ""))
    await enforce_limit(f"user:{user.id}", "login_mfa", max_requests=5, window_seconds=300, strict=True)
    kind = mfa.check_code(db, user, str(payload.get("code") or ""))
    if kind is None:
        audit(request, db, "auth.mfa_failed", user=user, resource_type="user", resource_id=user.id, outcome="denied")
        raise ServiceError("That code is not right (each code works once).", 401)
    audit(request, db, "auth.login", user=user, resource_type="user", resource_id=user.id,
          details={"mfa": kind, **({"recovery_codes_left": len(user.mfa_recovery or [])} if kind == "recovery" else {})})
    return _login_response(db, request, response, user)


@router.post("/mfa/setup")
def mfa_setup(request: Request, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    """Step 1 of turning on two-step sign-in: a new secret for the authenticator app (QR / otpauth link, or typed)."""
    from ..services import mfa

    result = mfa.start_setup(db, user)
    audit(request, db, "auth.mfa_setup_started", user=user, resource_type="user", resource_id=user.id)
    return result


@router.post("/mfa/enable")
async def mfa_enable(request: Request, payload: dict = Body(...), user: UserRecord = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """Step 2: a current code proves the app is set up. Returns 10 recovery codes - shown ONCE."""
    from ..services import mfa

    await enforce_limit(f"user:{user.id}", "mfa_enable", max_requests=10, window_seconds=300, strict=True)
    codes = mfa.enable(db, user, str(payload.get("code") or ""))
    audit(request, db, "auth.mfa_enabled", user=user, resource_type="user", resource_id=user.id)
    return {"recovery_codes": codes}


@router.post("/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
async def mfa_disable(request: Request, payload: dict = Body(...), user: UserRecord = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    """Needs the password AND a current code (or a recovery code)."""
    from ..services import mfa

    await enforce_limit(f"user:{user.id}", "mfa_disable", max_requests=5, window_seconds=300, strict=True)
    if not await run_in_threadpool(auth.verify_password, str(payload.get("password") or ""), user.password_hash):
        raise ServiceError("The password is not correct.", 400)
    mfa.disable(db, user, str(payload.get("code") or ""))
    audit(request, db, "auth.mfa_disabled", user=user, resource_type="user", resource_id=user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, db: Session = Depends(get_db)):
    token = session_token_from_request(request)
    if token:
        user_id = auth.validate_session(db, token)
        if auth.revoke_session(db, token):
            audit(request, db, "auth.logout", user=auth.find_user_by_id(db, user_id) if user_id else None,
                  resource_type="user", resource_id=user_id or "")
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(get_settings().session_cookie_name, path="/")
    return response


@router.post("/logout-all")
def logout_all(request: Request, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    revoked = auth.revoke_all_sessions_for_user(db, user.id)
    audit(request, db, "auth.logout_all", resource_type="user", resource_id=user.id, details={"sessions": revoked})
    return {"revoked": revoked}


@router.get("/me", response_model=UserRead)
def me(user: UserRecord = Depends(get_current_user)):
    return user


@router.get("/api-keys", response_model=list[ApiKeyRead])
def list_keys(user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    return auth.list_api_keys(db, user.id)


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
def create_key(payload: ApiKeyCreate, request: Request, user: UserRecord = Depends(get_current_user),
               db: Session = Depends(get_db)):
    raw, record = auth.create_api_key(db, user.id, payload.label, scope=payload.scope, workspace_id=payload.workspace_id)
    audit(request, db, "api_key.create", resource_type="api_key", resource_id=record.id,
          details={"label": record.label, "prefix": record.prefix, "scope": record.scope,
                   "workspace_id": record.workspace_id})
    return ApiKeyCreated(**ApiKeyRead.model_validate(record).model_dump(), key=raw)


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_key(key_id: int, request: Request, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    if not auth.revoke_api_key(db, user.id, key_id):
        raise ServiceError("API key not found.", 404)
    audit(request, db, "api_key.revoke", resource_type="api_key", resource_id=key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
