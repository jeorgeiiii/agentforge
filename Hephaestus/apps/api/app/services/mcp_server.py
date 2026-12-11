"""Hephaestus as an MCP server: Claude Desktop, Claude Code, Cursor (any MCP client) can use a workspace's tools.

Transport: MCP Streamable HTTP, stateless - one JSON-RPC message per POST, answered with plain JSON (no session, no
server-initiated stream). Login: a person's own API key (Authorization: Bearer af_...) or an OAuth access token, so a client acts AS that
person, with exactly their workspace role. Nothing is exposed by default.

Tools a client sees:
  * one tool per workflow whose PUBLISHED version has "Expose as MCP tool" switched on (definition "mcp": {"enabled":
    true, "tool_name"?, "description"?}) - calling it starts a normal run of the published version (every check:
    edit rights, pause switch, quotas, approvals, audit log; runs show as trigger "mcp"). Short runs return their
    result; longer ones (or ones waiting for an approval) return the run id for get_run_status.
  * get_run_status - a run of an exposed workflow in this workspace.
  * business_objects - read-only object requests (find / get / related / count / describe) on the published
    Ontology, needs build.data.view; values come back masked exactly as an AI agent would see them. Never SQL.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any

from sqlalchemy.orm import Session

from ..models import GraphRecord, RunRecord, UserRecord
from .common import Forbidden, NotFound, ServiceError

SERVER_NAME = "hephaestus"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")   # newest first; we answer with the client's if known
MAX_TEXT = 20_000            # characters of a tool result
WAIT_SECONDS = 25            # how long tools/call waits for a run before handing back its id
INPUT_REF = re.compile(r"\$(?:trigger|input)\.([A-Za-z_][A-Za-z0-9_]*)")
_TOOL_SAFE = re.compile(r"[^A-Za-z0-9_-]+")
FIXED_TOOLS = ("get_run_status", "business_objects")

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602


class McpError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


# ------------------------------------------------------------------------------------------------ tools

def _published(db: Session, graph: GraphRecord) -> dict[str, Any] | None:
    from .graphs import get_published_version

    version = get_published_version(db, graph)
    return version.definition if version is not None else None


def tool_name_for(graph: GraphRecord, definition: dict[str, Any]) -> str:
    wanted = str((definition.get("mcp") or {}).get("tool_name") or "").strip() or f"run_{graph.name}"
    name = _TOOL_SAFE.sub("_", wanted).strip("_").lower()[:56] or "run_workflow"
    return f"{name}_{graph.id}" if not name.endswith(f"_{graph.id}") else name   # unique per workflow


def input_names(definition: dict[str, Any]) -> list[str]:
    """What a run asks for: every $input.<name> / $trigger.<name> its blocks use (the editor's Run window does the same)."""
    found: dict[str, None] = {}
    for node in definition.get("nodes") or []:
        for name in INPUT_REF.findall(json.dumps(node.get("config") or {})):
            found[name] = None
    return list(found)


def exposed_workflows(db: Session, user_id: int | None, workspace_id: int) -> list[tuple[GraphRecord, dict[str, Any]]]:
    from .graphs import list_graphs_for_workspace

    out = []
    for graph in list_graphs_for_workspace(db, user_id, workspace_id):
        definition = _published(db, graph)
        if definition and (definition.get("mcp") or {}).get("enabled") is True:
            out.append((graph, definition))
    return out


def _workflow_tool(graph: GraphRecord, definition: dict[str, Any]) -> dict[str, Any]:
    settings = definition.get("mcp") or {}
    names = input_names(definition)
    about = str(settings.get("description") or graph.description or "").strip()
    return {
        "name": tool_name_for(graph, definition),
        "title": graph.name,
        "description": (f"{about} " if about else "") + f"Runs the Hephaestus workflow '{graph.name}' (published "
                       f"version). Returns its result, or a run id to check with get_run_status when it takes longer "
                       f"or waits for a person's approval.",
        "inputSchema": {"type": "object", "properties": {n: {"description": f"Workflow input '{n}'."} for n in names},
                        "additionalProperties": True},
        "annotations": {"title": graph.name, "readOnlyHint": False, "destructiveHint": False,
                        "openWorldHint": False},
    }


def _object_types(db: Session, workspace_id: int) -> dict[str, Any]:
    from .ontology import ensure_for_workspace, published_definition

    definition = published_definition(db, ensure_for_workspace(db, workspace_id)) or {}
    return {name: entry for name, entry in (definition.get("types") or {}).items() if entry.get("mappings")}


def _can(db: Session, user_id: int | None, workspace_id: int, permission: str) -> bool:
    from .permissions import require

    try:
        require(db, user_id, workspace_id, permission)
        return True
    except (Forbidden, NotFound, ServiceError):
        return False


def list_tools(db: Session, user_id: int | None, workspace_id: int, rights: set[str] | None = None) -> list[dict[str, Any]]:
    """`rights` (least privilege): "run" -> workflow tools; "read" -> business_objects; either -> get_run_status."""
    rights = {"run", "read"} if rights is None else rights
    tools = [_workflow_tool(g, d) for g, d in exposed_workflows(db, user_id, workspace_id)] if "run" in rights else []
    tools.append({
        "name": "get_run_status",
        "title": "Run status",
        "description": "Status and result of a run started by one of this workspace's workflow tools.",
        "inputSchema": {"type": "object", "properties": {"run_id": {"type": "integer"}}, "required": ["run_id"],
                        "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    })
    types = _object_types(db, workspace_id) if "read" in rights and _can(db, user_id, workspace_id, "build.data.view") else {}
    if types:
        listed = ", ".join(f"{n} ({(e.get('label') or n)})" for n, e in list(types.items())[:60])
        tools.append({
            "name": "business_objects",
            "title": "Business objects",
            "description": "Read-only look-ups in the company's business objects (never SQL). Start with action "
                           "'describe' for a type's properties and links; then 'find' with filters [{property, op, "
                           "value}] (op: =, !=, <, <=, >, >=, contains, in, is_null), 'get' one by key, 'related' to "
                           "follow a link, or 'count' per value of a property (group_by). Masked values stay masked; "
                           "counts under 5 come back as \"<5\". 'truncated': true means more records exist - prefer "
                           "'count' or narrower filters; to get the rest, ask again with page = the answer's next_page "
                           f"(same filters and order). Types: {listed}" + (" ..." if len(types) > 60 else ""),
            "inputSchema": {"type": "object", "additionalProperties": False, "required": ["action", "type"], "properties": {
                "action": {"type": "string", "enum": ["describe", "find", "get", "related", "count"]},
                "type": {"type": "string", "enum": list(types)[:300]},
                "filters": {"type": "array", "items": {"type": "object"}},
                "key": {"description": "The record's key (get / related)."},
                "link": {"type": "string", "description": "A link name from describe (related)."},
                "order": {"type": "string", "description": "A property; '-' in front for largest/newest first."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                "group_by": {"type": "string"}, "bucket": {"type": "string", "enum": ["day", "week", "month"]},
                "page": {"type": "string", "description": "next_page of the previous answer (find / related)."},
            }},
            "annotations": {"readOnlyHint": True, "openWorldHint": False},
        })
    return tools


# ------------------------------------------------------------------------------------------------ calls

def _text_result(value: Any, *, error: bool = False) -> dict[str, Any]:
    text = value if isinstance(value, str) else json.dumps(value, default=str, indent=1, ensure_ascii=False)
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT] + f"\n...(cut at {MAX_TEXT} characters)"
    result: dict[str, Any] = {"content": [{"type": "text", "text": text}], "isError": error}
    if isinstance(value, dict) and not error:
        result["structuredContent"] = value if len(text) < MAX_TEXT else {"note": "result too large; see the text"}
    return result


def _run_summary(db: Session, run: RunRecord) -> dict[str, Any]:
    from .observability import get_run_details

    details = get_run_details(db, run)
    info = details["run"]
    summary: dict[str, Any] = {"run_id": run.id, "workflow_id": run.graph_id, "status": info["status"]}
    if info.get("waiting_for"):
        summary["waiting_for"] = info["waiting_for"]
        summary["note"] = "The workflow is waiting for a person (an approval) in Hephaestus. Check again later."
    if info["status"] in ("queued", "running"):
        summary["note"] = "Still running. Call get_run_status again in a little while."
    if info.get("output") is not None:
        summary["output"] = info["output"]
    if info.get("error"):
        summary["error"] = info["error"]
    return summary


async def _call_workflow(db: Session, user: UserRecord | None, workspace_id: int, graph: GraphRecord,
                         arguments: dict[str, Any]) -> dict[str, Any]:
    from .runs import start_run

    run = await start_run(db, graph, arguments, user_id=user.id if user else None, trigger_kind="mcp",
                          use_published=True, started_by=user.id if user else None)
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        db.refresh(run)
        if run.status not in ("queued", "running"):
            break
        await asyncio.sleep(1)
    db.refresh(run)
    return _run_summary(db, run)


def _run_status(db: Session, user_id: int | None, workspace_id: int, arguments: dict[str, Any]) -> dict[str, Any]:
    from .authz import can_user_view_graph

    try:
        run_id = int(arguments.get("run_id"))
    except (TypeError, ValueError) as error:
        raise McpError(INVALID_PARAMS, "run_id must be a number.") from error
    run = db.get(RunRecord, run_id)
    graph = db.get(GraphRecord, run.graph_id) if run is not None else None
    if run is None or graph is None or graph.workspace_id != workspace_id or not can_user_view_graph(db, user_id, graph):
        raise McpError(INVALID_PARAMS, "No such run in this workspace.")
    return _run_summary(db, run)


def _objects(db: Session, user_id: int | None, workspace_id: int, arguments: dict[str, Any]) -> dict[str, Any]:
    from . import objects

    if not _can(db, user_id, workspace_id, "build.data.view"):
        raise Forbidden("Your role can't look up business objects in this workspace.")
    types = list(_object_types(db, workspace_id))
    request = {k: v for k, v in arguments.items() if k in ("action", "type", "filters", "key", "link", "order", "limit",
                                                          "group_by", "bucket", "last", "page")}
    return objects.run_request(db, workspace_id, request, types)


async def call_tool(db: Session, user: UserRecord | None, workspace_id: int, name: Any, arguments: Any,
                    request=None, rights: set[str] | None = None) -> dict[str, Any]:
    from .audit import audit

    user_id = user.id if user else None
    if not isinstance(name, str) or not name:
        raise McpError(INVALID_PARAMS, "Tool name is required.")
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise McpError(INVALID_PARAMS, "Tool arguments must be an object.")
    details: dict[str, Any] = {"tool": name}
    try:
        rights = {"run", "read"} if rights is None else rights
        needed = "read" if name == "business_objects" else (None if name == "get_run_status" else "run")
        if needed and needed not in rights:   # least privilege: this key / sign-in was not given that right
            raise Forbidden(f"This connection may not use '{name[:64]}' (it was allowed: {', '.join(sorted(rights)) or 'nothing'}).")
        if name == "get_run_status":
            result = _run_status(db, user_id, workspace_id, arguments)
        elif name == "business_objects":
            result = _objects(db, user_id, workspace_id, arguments)
            details.update(type=result.get("type"), rows=result.get("row_count"))
        else:
            match = next(((g, d) for g, d in exposed_workflows(db, user_id, workspace_id)
                          if tool_name_for(g, d) == name), None)
            if match is None:
                raise McpError(INVALID_PARAMS, f"Unknown tool '{name[:64]}'. List the tools again.")
            details["graph_id"] = match[0].id
            result = await _call_workflow(db, user, workspace_id, match[0], arguments)
            details["run_id"] = result.get("run_id")
    except McpError:
        raise
    except (Forbidden, NotFound, ServiceError) as error:   # e.g. no edit rights, paused, quota, invalid request
        audit(request, db, "mcp.tool_call", resource_type="workspace", resource_id=workspace_id,
              workspace_id=workspace_id, details={**details, "error": str(error)[:300]}, outcome="denied")
        return _text_result(str(getattr(error, "message", None) or error), error=True)
    audit(request, db, "mcp.tool_call", resource_type="workspace", resource_id=workspace_id,
          workspace_id=workspace_id, details=details)
    return _text_result(result)


# ------------------------------------------------------------------------------------------------ JSON-RPC

def _negotiate(requested: Any) -> str:
    return requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]


async def handle_message(db: Session, user: UserRecord | None, workspace_id: int, message: Any,
                         request=None, rights: set[str] | None = None) -> dict[str, Any] | None:
    """One JSON-RPC message -> its response (None for a notification, which gets no answer)."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": INVALID_REQUEST, "message": "Not a JSON-RPC 2.0 request."}}
    method, params = message["method"], message.get("params") or {}
    is_notification = "id" not in message
    try:
        if not isinstance(params, dict):
            raise McpError(INVALID_PARAMS, "params must be an object.")
        if method == "initialize":
            result: Any = {
                "protocolVersion": _negotiate(params.get("protocolVersion")),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "title": "Hephaestus", "version": SERVER_VERSION},
                "instructions": "Hephaestus workflows and business objects of one workspace. Workflow tools start "
                                "real runs (approvals and audit apply); business_objects is read-only.",
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": list_tools(db, user.id if user else None, workspace_id, rights)}
        elif method == "tools/call":
            result = await call_tool(db, user, workspace_id, params.get("name"), params.get("arguments"), request,
                                     rights)
        elif method.startswith("notifications/"):
            return None
        else:
            raise McpError(METHOD_NOT_FOUND, f"Method '{method[:60]}' is not supported.")
    except McpError as error:
        if is_notification:
            return None
        return {"jsonrpc": "2.0", "id": message.get("id"), "error": {"code": error.code, "message": error.message}}
    if is_notification:
        return None
    return {"jsonrpc": "2.0", "id": message.get("id"), "result": result}
