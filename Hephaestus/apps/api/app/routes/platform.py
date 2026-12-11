"""Product modules: what this deployment shows (everyone) and the super admin's switchboard."""

from typing import Any

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db, get_optional_user
from ..models import UserRecord
from ..services import editions
from ..services.audit import audit
from ..services.common import ServiceError

router = APIRouter(prefix="/platform", tags=["platform"])


@router.get("/modules")
def my_modules(user: UserRecord | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    """Enabled product modules only - the web app builds its menus from this. Switched-off modules are not listed."""
    view = editions.module_view(db)
    return {
        "enabled": [m["key"] for m in view["modules"] if m["enabled"]],
        "modules": [{k: m[k] for k in ("key", "label", "available")} for m in view["modules"] if m["enabled"]],
        "is_superadmin": editions.is_superadmin(user),
    }


@router.get("/admin/modules")
def admin_modules(user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    """Super admin: every licensed module with its on/off state, and the edition this deployment was shipped as."""
    editions.require_superadmin(user)
    return editions.module_view(db)


@router.put("/admin/modules")
def set_modules(request: Request, payload: dict[str, Any] = Body(...),
                user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    """Super admin: body {"enabled": ["agent_studio", ...]}. Only licensed modules can be switched on."""
    enabled = payload.get("enabled")
    if not isinstance(enabled, list):
        raise ServiceError('Send {"enabled": [module keys]}.', 422)
    try:
        view = editions.set_enabled_modules(db, user, enabled)
    except Exception:
        audit(request, db, "platform.modules.update", user=user, resource_type="platform",
              details={"enabled": enabled}, outcome="failure")
        raise
    audit(request, db, "platform.modules.update", user=user, resource_type="platform",
          details={"enabled": [m["key"] for m in view["modules"] if m["enabled"]]})
    return view


@router.post("/test-email")
async def send_test_email(request: Request, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    """Check the email setup (platform gap 6): sends one test email to YOUR OWN address only (so this can't be used to
    mail anyone else). Owners of a workspace only; 3 per 10 minutes. Says whether a real mail server took it."""
    from ..config import get_settings
    from ..rate_limiter import enforce_limit
    from ..services.authz import list_workspaces_for_user
    from ..services.mailer import send_email

    if not any(role == "owner" for _, role in list_workspaces_for_user(db, user.id)):
        raise ServiceError("Only workspace owners can send a test email.", 403)
    await enforce_limit(f"user:{user.id}", "test-email", max_requests=3, window_seconds=600)
    settings = get_settings()
    delivered = await send_email(user.email, "Hephaestus test email",
                                 "This is a test email from Hephaestus. If you can read it, invitations, sign-up links "
                                 "and password resets will reach people too.\n\nYou can ignore this message.")
    audit(request, db, "platform.test_email", user=user, resource_type="user", resource_id=user.id,
          details={"backend": settings.mail_backend, "handed_to_server": delivered})
    if settings.mail_backend == "smtp" and not delivered:
        raise ServiceError("The mail server did not accept the test email - check SMTP_HOST, port, user, password "
                           "and MAIL_FROM (details are in the API log).", 502)
    return {"to": user.email, "backend": settings.mail_backend, "delivered": delivered,
            "note": "Sent through the mail server." if delivered else
                    "MAIL_BACKEND=console: the email was only written to the API log - set up SMTP to send for real."}
