"""MCP endpoint: POST /mcp/{workspace_id} - Hephaestus as an MCP server (services/mcp_server.py).

Claude Desktop / Claude Code / Cursor connect with the person's own API key:
    URL      http(s)://<api host>/mcp/<workspace id>
    header   Authorization: Bearer af_... (or an OAuth access token)
Stateless Streamable HTTP: every POST carries one JSON-RPC message and gets plain JSON back (202 for notifications).
GET (server-initiated stream) and DELETE (session end) are not offered: 405.
"""

import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from ..config import get_settings
from ..deps import get_db, get_optional_user
from ..models import UserRecord
from ..rate_limiter import rate_limit
from ..services import mcp_oauth, mcp_server
from ..services.authz import list_workspaces_for_user

router = APIRouter(tags=["mcp"])


def _rpc_error(code: int, message: str, status: int = 200, headers: dict | None = None) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": code, "message": message}},
                        status_code=status, headers=headers)


def _origin_allowed(request: Request) -> bool:
    """MCP's DNS-rebinding rule: a request sent by a web page must come from our own web app. Desktop and CLI
    clients send no Origin header at all."""
    origin = request.headers.get("origin")
    if not origin:
        return True
    settings = get_settings()
    allowed = {o.rstrip("/") for o in settings.cors_origin_list} | {settings.public_app_url.rstrip("/")}
    return origin.rstrip("/") in allowed


@router.post("/mcp/{workspace_id}", dependencies=[Depends(rate_limit(max_requests=120, window_seconds=60))])
async def mcp_post(workspace_id: int, request: Request, user: UserRecord | None = Depends(get_optional_user),
                   db: Session = Depends(get_db)):
    if not _origin_allowed(request):
        return _rpc_error(-32600, "This origin may not use the MCP endpoint.", 403)
    rights = {"run", "read"}   # least privilege: what this key / token may do here
    if user is not None:      # a session or an API key: a limited key has its own rights and maybe one workspace
        scope = getattr(request.state, "api_key_scope", "full")
        key_workspace = getattr(request.state, "api_key_workspace", None)
        if key_workspace is not None and key_workspace != workspace_id:
            return _rpc_error(-32001, "This API key is limited to another workspace.", 403)
        rights = {"run", "read"} if scope == "full" else {scope}
    else:                     # an OAuth access token (Claude Desktop, claude.ai ...) - only for this workspace
        header = request.headers.get("authorization", "")
        found = mcp_oauth.access_for_token(db, header[7:].strip(), workspace_id) \
            if header.lower().startswith("bearer ") else None
        if found:
            user, rights = found
    if user is None:   # always a real person, even when the web app runs without sign-in
        metadata = f"{mcp_oauth.issuer()}/.well-known/oauth-protected-resource{request.url.path}"
        return _rpc_error(-32001, "Sign in: connect this app with OAuth, or send Authorization: Bearer <your Hephaestus "
                                  "API key>.", 401,
                          {"WWW-Authenticate": f'Bearer realm="hephaestus-mcp", resource_metadata="{metadata}"'})
    if workspace_id not in {w.id for w, _ in list_workspaces_for_user(db, user.id)}:
        return _rpc_error(-32001, "You are not a member of this workspace.", 403)
    try:
        message = json.loads(await request.body() or b"null")
    except (ValueError, UnicodeDecodeError):
        return _rpc_error(mcp_server.PARSE_ERROR, "The body is not valid JSON.", 400)
    if isinstance(message, list):
        return _rpc_error(mcp_server.INVALID_REQUEST, "Send one JSON-RPC message per request (no batches).", 400)
    answer = await mcp_server.handle_message(db, user, workspace_id, message, request, rights=rights)
    if answer is None:
        return Response(status_code=202)
    return JSONResponse(answer, headers={"MCP-Protocol-Version": mcp_server.PROTOCOL_VERSIONS[0]})


@router.get("/mcp/{workspace_id}")
@router.delete("/mcp/{workspace_id}")
def mcp_not_offered(workspace_id: int):
    return Response(status_code=405, headers={"Allow": "POST"})
