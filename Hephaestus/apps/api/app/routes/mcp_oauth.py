"""OAuth sign-in for Hephaestus's MCP endpoint (services/mcp_oauth.py): metadata, registration, authorize, token.

The app-facing addresses are public (that's how OAuth works); the consent answer and "Connected apps" need the person's
own sign-in to Hephaestus. The access token itself is checked by routes/mcp.py.
"""

import html
from typing import Any

from fastapi import APIRouter, Body, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import UserRecord
from ..rate_limiter import rate_limit
from ..services import mcp_oauth as svc
from ..services.audit import audit

router = APIRouter(tags=["mcp-oauth"])
NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}


def _error(error: svc.OAuthError) -> JSONResponse:
    return JSONResponse({"error": error.error, "error_description": error.description}, status_code=error.status,
                        headers=NO_STORE)


@router.get("/.well-known/oauth-authorization-server")
@router.get("/.well-known/oauth-authorization-server/{rest:path}")
@router.get("/.well-known/openid-configuration")
def authorization_server_metadata(rest: str = ""):
    return svc.server_metadata()


@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/{rest:path}")
def protected_resource_metadata(rest: str = ""):
    """RFC 9728; the path after the well-known part is the MCP address it describes (e.g. /mcp/3)."""
    return svc.resource_metadata(f"{svc.issuer()}/{rest}".rstrip("/") if rest else svc.issuer())


@router.post("/oauth/register", status_code=201, dependencies=[Depends(rate_limit(max_requests=10, window_seconds=60))])
def register(payload: Any = Body(...), db: Session = Depends(get_db)):
    try:
        return JSONResponse(svc.register_client(db, payload), status_code=201, headers=NO_STORE)
    except svc.OAuthError as error:
        return _error(error)


def _error_page(error: svc.OAuthError) -> HTMLResponse:
    return HTMLResponse(
        "<!doctype html><meta charset='utf-8'><title>Hephaestus</title><body style='font-family:system-ui;"
        "background:#16181f;color:#e5e7eb;display:grid;place-items:center;min-height:90vh;margin:0'>"
        f"<div style='max-width:440px;padding:16px;text-align:center'><h2>Can't connect this app</h2>"
        f"<p>{html.escape(error.description)}</p></div></body>", status_code=400)


@router.get("/oauth/authorize", dependencies=[Depends(rate_limit(max_requests=30, window_seconds=60))])
def authorize(request: Request, db: Session = Depends(get_db)):
    """From the app's browser window: checked here, answered by the person on the web app's consent page."""
    try:
        return RedirectResponse(svc.start_authorize(db, dict(request.query_params)), status_code=302)
    except svc.OAuthError as error:   # an unknown app or redirect address: never redirect there
        return _error_page(error)


@router.get("/oauth/authorize/info")
def authorize_info(request: str, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return svc.consent_info(db, user, request)
    except svc.OAuthError as error:
        return _error(error)


@router.post("/oauth/authorize/decision")
def authorize_decision(http: Request, payload: dict[str, Any] = Body(...), user: UserRecord = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Body {"request", "workspace_id", "approve"} -> {"redirect_to"}: where the browser goes back to the app."""
    approve = payload.get("approve") is True
    try:
        target = svc.decide(db, user, payload.get("request"), payload.get("workspace_id"), approve)
    except svc.OAuthError as error:
        return _error(error)
    audit(http, db, "mcp_oauth.approve" if approve else "mcp_oauth.deny", resource_type="workspace",
          resource_id=payload.get("workspace_id") or "", workspace_id=payload.get("workspace_id") if approve else None)
    return {"redirect_to": target}


@router.post("/oauth/token", dependencies=[Depends(rate_limit(max_requests=60, window_seconds=60))])
async def token(request: Request, db: Session = Depends(get_db)):
    form = dict(await request.form())
    try:
        return JSONResponse(svc.exchange(db, form), headers=NO_STORE)
    except svc.OAuthError as error:
        return _error(error)


@router.post("/oauth/revoke", dependencies=[Depends(rate_limit(max_requests=30, window_seconds=60))])
async def revoke(request: Request, db: Session = Depends(get_db)):
    form = dict(await request.form())
    svc.revoke_token(db, form.get("token"))
    return Response(status_code=200)


@router.get("/oauth/connections")
def list_connections(user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)):
    """The person's connected apps, and the MCP address base apps connect to (the API's public address)."""
    return {"mcp_base": f"{svc.issuer()}/mcp", "connections": svc.connections(db, user)}


@router.delete("/oauth/connections")
def disconnect(http: Request, client_id: str, workspace_id: int, user: UserRecord = Depends(get_current_user),
               db: Session = Depends(get_db)):
    ended = svc.disconnect(db, user, client_id, workspace_id)
    audit(http, db, "mcp_oauth.disconnect", resource_type="workspace", resource_id=workspace_id,
          workspace_id=workspace_id, details={"client_id": client_id, "tokens": ended})
    return Response(status_code=204)
