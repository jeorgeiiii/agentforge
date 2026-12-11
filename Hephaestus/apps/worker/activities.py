"""Temporal activities: run a single node, checkpoint run state, fire schedules."""

import base64
import mimetypes
import json
import re
import logging
import time
from typing import Any

from urllib.parse import quote

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

import agentforge_core  # noqa: F401 - registers built-in node specs
from agentforge_core.expressions import ExpressionError, build_expression_context, render_parameter, render_template
from agentforge_core.connectors import auth_headers, build_request, get_connector, list_connectors, read_result
from agentforge_core.human_input import notion_properties
from claude_adapter import RetryableClaudeError, chat as claude_chat, is_claude_key
from agentforge_core.ai_blocks import (BATCH_SIZE, DRAFT_BATCH, MAX_ITEMS, build_draft_messages, build_messages,
                                       check_draft, item_text, normalise_categories, parse_drafts, parse_results,
                                       router_messages, router_pick, summarise)
from agentforge_core.data_blocks import check_rules, clean_table, parse_date, reconcile, rows_from
from agentforge_core.schedule_blocks import find_slots, plan_bookings
from agentforge_core.timezones import today_in
from agentforge_core.document_blocks import extract_messages, normalise_fields, ocr_messages, parse_fields

import documents
import fhir_client
from agentforge_core.fhir import (DEFAULT_RESULTS as FHIR_DEFAULT_RESULTS, MAX_RESULTS as FHIR_MAX_RESULTS,
                                  check_id, check_params, check_resource_type, check_server_settings, flatten)
from agentforge_core.consent import detect_reply
from agentforge_core.masking import mask_rows, validate_masking
from agentforge_core.summary_blocks import build_messages as summary_messages, check_statements, prepare_records
from agentforge_core.summary_blocks import render as render_summary
from agentforge_core.registry import get_node_executor, register_node_executor
from agentforge_core.runtime import evaluate_condition, merge_branches

import api_client
from ssrf import fhir_url_check, private_fhir_allowed, validate_public_http_url

log = logging.getLogger(__name__)

MAX_RESPONSE_BYTES = 1_000_000
MAX_FILE_BYTES = 25 * 1024 * 1024  # keep in line with the API's MAX_FILE_BYTES
RESTRICTED_HEADERS = {"host", "content-length", "transfer-encoding"}


class NodeContext:
    """Everything an executor needs to run one node."""

    def __init__(self, request: dict[str, Any]):
        self.node: dict[str, Any] = request["node"]
        self.input: Any = request.get("input")
        self.inputs: dict[str, Any] = request.get("inputs") or {}
        self.run_input: Any = request.get("run_input")
        self.order: list[str] = request.get("order") or []
        self.usage: dict[str, int] | None = None  # set by nodes that call an LLM
        self.workflow_id: str = (request.get("run") or {}).get("workflow_id", "")
        self.expressions = build_expression_context(
            run_input=self.run_input,
            node_outputs=request.get("node_outputs") or {},
            labels=request.get("labels") or {},
            current_input=self.input,
            run_meta=request.get("run") or {},
            variables=request.get("variables") or {},
            tool_args=request.get("tool_args"),
        )

    @property
    def raw_config(self) -> dict[str, Any]:
        return self.node.get("config") or {}

    def param(self, name: str, default: Any = None) -> Any:
        return render_parameter(self.raw_config.get(name, default), self.expressions)


# --------------------------------------------------------------------------- #
# Node executors - each returns {output_handle: value}
# --------------------------------------------------------------------------- #


async def _passthrough(ctx: NodeContext) -> dict[str, Any]:
    return {"main": ctx.input}


async def _template(ctx: NodeContext) -> dict[str, Any]:
    return {"main": render_template(str(ctx.raw_config.get("template", "")), ctx.expressions)}


async def _set(ctx: NodeContext) -> dict[str, Any]:
    fields = ctx.param("fields", {}) or {}
    if not isinstance(fields, dict):
        raise ValueError("Set node 'fields' must be an object.")
    base = dict(ctx.input) if ctx.raw_config.get("keep_input") and isinstance(ctx.input, dict) else {}
    base.update(fields)
    return {"main": base}


async def _if(ctx: NodeContext) -> dict[str, Any]:
    branch = "true" if evaluate_condition(ctx.raw_config.get("condition"), ctx.expressions) else "false"
    return {branch: ctx.input}


async def _switch(ctx: NodeContext) -> dict[str, Any]:
    for case in ctx.raw_config.get("cases") or []:
        if evaluate_condition(case.get("condition"), ctx.expressions):
            return {str(case.get("id")): ctx.input}
    return {"default": ctx.input}


async def _merge(ctx: NodeContext) -> dict[str, Any]:
    mode = ctx.raw_config.get("mode", "append")
    return {"main": merge_branches(ctx.inputs, mode=mode, key=ctx.raw_config.get("key"), order=ctx.order)}


# --------------------------------------------------------------------------- files


def is_file_ref(value: Any) -> bool:
    return isinstance(value, dict) and isinstance(value.get("$file"), dict) and "id" in value["$file"]


async def store_file(data: bytes, name: str, mime: str, workflow_id: str) -> dict[str, Any]:
    """Store bytes through the API; returns the {"$file": ...} reference nodes pass around."""
    response = await api_client.call_raw("POST", "/internal/files", content=data, headers={
        "X-File-Name": name.encode("ascii", "replace").decode(), "X-File-Mime": mime, "X-Workflow-Id": workflow_id})
    return response.json()


async def read_file_ref(ref: Any, workflow_id: str) -> tuple[bytes, str]:
    if not is_file_ref(ref):
        raise ValueError('body_file must be a file reference like {"$file": {"id": ...}}.')
    response = await api_client.call_raw("GET", f"/internal/files/{ref['$file']['id']}?workflow_id={workflow_id}")
    return response.content, response.headers.get("content-type", "application/octet-stream").split(";")[0]


def _filename_from(response: httpx.Response, url: str) -> str:
    """Name from Content-Disposition, else the URL; always with an extension matching the type."""
    disposition = response.headers.get("content-disposition", "")
    if "filename=" in disposition:
        name = disposition.split("filename=", 1)[1].strip().strip('"').split(";")[0]
    else:
        name = url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
    name = name or "download"
    if "." not in name:
        mime = response.headers.get("content-type", "").split(";")[0].strip()
        name += mimetypes.guess_extension(mime) or ""
    return name


async def fetch_credential(credential_id: Any, workflow_id: str) -> dict[str, Any]:
    """Decrypted saved key from the API. The run's workflow_id lets the API refuse keys that
    belong to a different workspace than the workflow being run."""
    query = f"?workflow_id={quote(workflow_id, safe='')}" if workflow_id else ""
    return await api_client.call("GET", f"/internal/credentials/{int(credential_id)}{query}")


async def _auth_headers(config: dict[str, Any], workflow_id: str = "") -> dict[str, str]:
    credential_id = config.get("credential_id")
    auth_type = config.get("auth_type", "bearer" if credential_id else "none")
    if not credential_id or auth_type == "none":
        return {}
    credential = await fetch_credential(credential_id, workflow_id)
    data: dict[str, Any] = credential.get("data") or {}
    secret = data.get("access_token") or data.get("token") or data.get("api_key") or data.get("value")
    if auth_type == "bearer":
        if not secret:
            raise ValueError("Credential has no token/api_key for bearer auth.")
        return {"Authorization": f"Bearer {secret}"}
    if auth_type == "header":
        name = config.get("auth_header_name") or data.get("header_name") or "X-API-Key"
        if not secret:
            raise ValueError("Credential has no value for header auth.")
        return {str(name): str(secret)}
    if auth_type == "basic":
        raw = f"{data.get('username', '')}:{data.get('password', '')}".encode()
        return {"Authorization": "Basic " + base64.b64encode(raw).decode()}
    raise ValueError(f"Unsupported auth_type '{auth_type}'.")


async def _http(ctx: NodeContext) -> dict[str, Any]:
    url = str(ctx.param("url", ""))
    await validate_public_http_url(url)
    method = str(ctx.param("method", "GET")).upper()
    if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
        raise ValueError("HTTP node method must be GET, POST, PUT, PATCH or DELETE.")
    headers = ctx.param("headers", {}) or {}
    if not isinstance(headers, dict) or any(str(k).lower() in RESTRICTED_HEADERS for k in headers):
        raise ValueError("HTTP node headers must be a mapping without restricted headers.")
    headers = {str(k): str(v) for k, v in headers.items()}
    headers.update(await _auth_headers(ctx.raw_config, ctx.workflow_id))

    body = ctx.param("body")
    request_kwargs: dict[str, Any] = {}
    body_file = ctx.param("body_file")
    if body_file:
        content, file_mime = await read_file_ref(body_file, ctx.workflow_id)
        request_kwargs["content"] = content
        headers.setdefault("Content-Type", file_mime)
    elif isinstance(body, (dict, list)):
        request_kwargs["json"] = body
    elif body is not None:
        request_kwargs["content"] = str(body)
    as_file = ctx.raw_config.get("response_format") == "file"
    limit = MAX_FILE_BYTES if as_file else MAX_RESPONSE_BYTES

    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False, trust_env=False) as client:
            async with client.stream(method, url, headers=headers, **request_kwargs) as response:
                response.raise_for_status()
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > limit:
                        raise ValueError(f"HTTP node response exceeded the {limit // (1024 * 1024)} MB limit."
                                         + ("" if as_file else ' Use response_format "file" for large/binary responses.'))
                    chunks.append(chunk)
                if as_file:
                    name = _filename_from(response, url)
                    mime = response.headers.get("content-type", "application/octet-stream").split(";")[0]
                    ref = await store_file(b"".join(chunks), name, mime, ctx.workflow_id)
                    return {"main": {"status_code": response.status_code, "body": ref, "file": ref}}
                text = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
                try:
                    data = json.loads(text) if "json" in response.headers.get("content-type", "") else text
                except json.JSONDecodeError:
                    data = text
                return {"main": {"status_code": response.status_code, "body": data}}
    except httpx.HTTPError as error:
        raise ValueError(f"HTTP node request failed: {error}") from error


class ConnectorRetryableError(RuntimeError):
    """Rate limited (429) or the service is down (5xx): Temporal retries the step with backoff."""


CONNECTOR_TIMEOUT_SECONDS = 20
_CONNECTOR_STATUS_HELP = {
    401: "the saved key was rejected - check it is correct and not expired",
    403: "the key is not allowed to do this - check its permissions/scopes",
    404: "not found - check the IDs/names, and that the key can see this item",
}


def _connector_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=CONNECTOR_TIMEOUT_SECONDS, follow_redirects=False, trust_env=False)


async def _notion_plain_properties(client: httpx.AsyncClient, connector: Any, request: dict[str, Any],
                                   headers: dict[str, str]) -> None:
    """People write Notion rows as "Name: Write report, Status: Done": read the database's columns once and put
    each plain value in its Notion form (title, select, number ...). Already-Notion values are left alone."""
    body = request.get("json") or {}
    values = body.get("properties")
    if not isinstance(values, dict) or all(isinstance(v, dict) for v in values.values()):
        return
    database_id = quote(str((body.get("parent") or {}).get("database_id", "")), safe="")
    reply = await client.get(f"{connector.base_url}/databases/{database_id}", headers=headers)
    if reply.status_code >= 400:
        hint = _CONNECTOR_STATUS_HELP.get(reply.status_code, "the request was refused")
        raise ValueError(f"Notion {reply.status_code}: could not read the database's columns ({hint}). "
                         "Check the Database ID and that the database is shared with your integration.")
    body["properties"] = notion_properties((reply.json() or {}).get("properties") or {}, values)


async def _connector(ctx: NodeContext) -> dict[str, Any]:
    """Integration node (Slack, GitHub, ...): build the request from the catalog, add the saved key, send it."""
    connector = get_connector(ctx.node["type"])
    config = {name: ctx.param(name) for name in ctx.raw_config}  # resolve {{ expressions }}
    request = build_request(connector, config)
    await validate_public_http_url(request["url"])
    headers = dict(request["headers"])
    if connector.needs_key:
        credential = await fetch_credential(ctx.raw_config.get("credential_id"), ctx.workflow_id)
        data: dict[str, Any] = credential.get("data") or {}
        key = data.get("api_key") or data.get("token") or data.get("access_token") or data.get("value")
        if not key:
            raise ValueError(f"The saved key for {connector.name} is empty.")
        headers.update(auth_headers(connector, str(key)))
    try:
        async with _connector_client() as client:
            if connector.id == "notion" and config.get("action") == "create_page":
                await _notion_plain_properties(client, connector, request, headers)
            response = await client.request(request["method"], request["url"], params=request["params"],
                                            json=request.get("json"), headers=headers)
    except httpx.HTTPError as error:
        raise ConnectorRetryableError(f"{connector.name} could not be reached: {error}") from error
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise ValueError(f"{connector.name} reply exceeded the 1 MB limit; ask for fewer results.")
    if response.status_code == 429 or response.status_code >= 500:
        raise ConnectorRetryableError(f"{connector.name} returned {response.status_code} (will retry).")
    try:
        payload: Any = response.json()
    except ValueError:
        payload = response.text
    if response.status_code >= 400:
        detail = payload.get("message") or payload.get("error") if isinstance(payload, dict) else str(payload)[:200]
        hint = _CONNECTOR_STATUS_HELP.get(response.status_code, "the request was refused")
        raise ValueError(f"{connector.name} {response.status_code}: {hint}. {str(detail or '')[:300]}".strip())
    action = str(config.get("action"))
    return {"main": {"ok": True, "status_code": response.status_code, "data": read_result(connector, action, payload)}}


async def _database(ctx: NodeContext) -> dict[str, Any]:
    """'Company database' block / agent tool. The query runs inside the API (which holds the encrypted address
    and checks this run's workspace); the worker only sends the request and gets rows back."""
    config = {name: ctx.param(name) for name in ctx.raw_config}
    source_id = config.get("data_source_id")
    if not source_id:
        raise ValueError("Pick a company database for this block.")
    body = {k: config.get(k) for k in ("action", "sql", "params", "table", "max_rows", "tables", "concepts")
            if config.get(k) is not None}
    query = f"?workflow_id={quote(ctx.workflow_id, safe='')}"
    try:
        result = await api_client.call("POST", f"/internal/data-sources/{int(source_id)}/run{query}", json=body,
                                       timeout=60)
    except api_client.InternalApiError as error:
        if error.status_code and 400 <= error.status_code < 500:  # the database's/validation message, not retryable
            raise ValueError(_api_detail(str(error))) from error
        raise
    return {"main": result}


async def _objects(ctx: NodeContext) -> dict[str, Any]:
    """'Business objects' block / agent tool: find, get or follow a link by name. The API compiles the request
    against the published ontology and checks the run's workspace; the types are read as built, never rendered."""
    types = ctx.raw_config.get("types")
    if not isinstance(types, list) or not types or not all(isinstance(t, str) for t in types):
        raise ValueError("Pick the object types this block may read (fixed names, not an expression).")
    request = ctx.param("request")
    if not isinstance(request, dict):
        raise ValueError("The Business objects block needs a request, e.g. "
                         '{"action": "find", "type": "referral", "filters": {"status": "open"}}.')
    path = f"/internal/ontology/objects?workflow_id={quote(ctx.workflow_id, safe='')}"
    try:
        result = await api_client.call("POST", path, json={"types": list(types), "request": request}, timeout=60)
    except api_client.InternalApiError as error:
        if error.status_code and 400 <= error.status_code < 500:
            raise ValueError(_api_detail(str(error))) from error
        raise
    return {"main": result}


async def _knowledge(ctx: NodeContext) -> dict[str, Any]:
    """'Knowledge' block / agent tool. The search runs inside the API, which checks that the knowledge base belongs
    to this run's workspace; the answer comes back with numbered citations ready to quote."""
    # read as built, never rendered: the sensitive-data check vetted this exact number before the run started
    kb_id = ctx.raw_config.get("knowledge_base_id")
    if isinstance(kb_id, bool) or not isinstance(kb_id, int) or kb_id < 1:
        raise ValueError("Pick a knowledge base for this block (a fixed knowledge base, not an expression).")
    query = str(ctx.param("query") or "").strip()
    if not query:
        raise ValueError("The Knowledge block needs a question.")
    body: dict[str, Any] = {"query": query[:2000]}
    if ctx.raw_config.get("limit") not in (None, ""):
        body["limit"] = int(ctx.param("limit"))
    path = f"/internal/knowledge/{int(kb_id)}/search?workflow_id={quote(ctx.workflow_id, safe='')}"
    try:
        result = await api_client.call("POST", path, json=body, timeout=60)
    except api_client.InternalApiError as error:
        if error.status_code and 400 <= error.status_code < 500:
            raise ValueError(_api_detail(str(error))) from error
        raise
    citations, parts = [], []
    for page in result.get("pages") or []:
        citations.append(f"[{len(citations) + 1}] {page['title']} ({page['type']}, version {page['version']})")
        parts.append(f"[{len(citations)}] {page['text']}")
    for passage in result.get("passages") or []:
        citations.append(f"[{len(citations) + 1}] {passage['document']}, page {passage['page']}")
        parts.append(f"[{len(citations)}] {passage['text']}")
    return {"main": {**result, "citations": citations, "text": "\n\n".join(parts),
                     "found": bool(parts)}}


def _rows_param(ctx: NodeContext, name: str = "rows") -> Any:
    """The block's rows setting, or - when it is left empty - the previous block's output."""
    value = ctx.param(name) if ctx.raw_config.get(name) not in (None, "") else ctx.input
    if value is None:
        raise ValueError(f"No rows to work on: connect this block after one that returns rows, or fill '{name}'.")
    return value


def _today(ctx: NodeContext):
    """The block's 'today' date, else today in its time zone (default Asia/Kolkata)."""
    raw = ctx.param("today")
    if not raw:
        return today_in(ctx.param("timezone") or None)
    parsed = parse_date(raw)
    if parsed is None:
        raise ValueError(f"today must be a date like 2026-11-12 (got {raw!r}).")
    return parsed


async def _clean_table(ctx: NodeContext) -> dict[str, Any]:
    """#1 Clean & organise data (exact, no AI)."""
    return {"main": clean_table(_rows_param(ctx), ctx.param("steps") or [], _today(ctx))}


async def _reconcile(ctx: NodeContext) -> dict[str, Any]:
    """#3 Match & reconcile two lists (exact, no AI)."""
    loose = ctx.param("loose")
    return {"main": reconcile(
        ctx.param("left_rows"), ctx.param("right_rows"), str(ctx.param("left_key")),
        ctx.param("right_key") or None, ctx.param("left_amount") or None, ctx.param("right_amount") or None,
        float(ctx.param("tolerance") or 0), True if loose is None else bool(loose),
        str(ctx.param("left_name") or "A"), str(ctx.param("right_name") or "B"))}


async def _check_rules(ctx: NodeContext) -> dict[str, Any]:
    """#4 Check against rules (exact, no AI)."""
    return {"main": check_rules(_rows_param(ctx), ctx.param("rules") or [], _today(ctx), ctx.param("id_field") or None)}


async def _classify(ctx: NodeContext) -> dict[str, Any]:
    """#5 Classify & route: one text, or a list in batches of BATCH_SIZE (one AI call per batch)."""
    config = ctx.raw_config
    categories = normalise_categories(ctx.param("categories"))
    allow_other = config.get("allow_other") is not False
    single = config.get("text") not in (None, "")
    if single:
        rows, texts = None, [item_text(ctx.param("text"))]
    else:
        rows = rows_from(_rows_param(ctx))
        if len(rows) > MAX_ITEMS:
            raise ValueError(f"{len(rows)} items is too many for one run (limit {MAX_ITEMS}); filter the list first.")
        field = ctx.param("text_field")
        texts = [item_text(row.get(field) if field else row) for row in rows]
    await ensure_llm_quota(ctx.workflow_id)
    results: list[dict[str, Any]] = []
    usage = {"input_tokens": 0, "output_tokens": 0, "llm_calls": 0}
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]
        body = {"model": str(ctx.param("model")), "temperature": 0, "response_format": {"type": "json_object"},
                "messages": build_messages(batch, categories, str(ctx.param("instructions") or ""), allow_other)}
        choice, used = await chat_completion(config.get("credential_id"), ctx.param("base_url"), body, ctx.workflow_id)
        for key in usage:
            usage[key] += used.get(key, 0)
        results += parse_results(choice["message"].get("content") or "", len(batch), categories, allow_other)
    ctx.usage = usage
    counts, text = summarise(results)
    if single:
        result = results[0]
        arrow = f" -> {result['route_to']}" if result["route_to"] else ""
        return {"main": {**result, "text": f"{result['category']}{arrow} ({result['confidence']}): {result['reason']}"}}
    labelled = [{**row, "category": r["category"], "route_to": r["route_to"], "confidence": r["confidence"],
                 "reason": r["reason"]} for row, r in zip(rows, results)]
    return {"main": {"rows": labelled, "by_category": counts, "text": text,
                     "low_confidence": sum(1 for r in results if r["confidence"] == "low")}}


async def _draft_message(ctx: NodeContext) -> dict[str, Any]:
    """#8 Draft messages (English): drafts only - never sends; every draft is checked against its facts."""
    config = ctx.raw_config
    channel, tone = str(ctx.param("channel") or "email"), str(ctx.param("tone") or "polite")
    single = config.get("facts") not in (None, "")
    skipped: list[dict[str, Any]] = []  # recipients who may not be contacted (consent check)
    if single:
        rows, facts = None, [item_text(ctx.param("facts"))]
    else:
        rows = rows_from(_rows_param(ctx))
        if len(rows) > MAX_ITEMS:
            raise ValueError(f"{len(rows)} recipients is too many for one run (limit {MAX_ITEMS}); filter the list first.")
        if ctx.param("contact_field"):
            purpose = str(ctx.param("purpose") or "service")
            answers = await consent_answers(ctx.workflow_id, [r.get(ctx.param("contact_field")) for r in rows],
                                            CONSENT_CHANNEL_OF_DRAFT.get(channel, "any"), purpose,
                                            "require_consent" if purpose == "marketing" else "opt_out_only")
            skipped = [{**r, "blocked_reason": a["reason"]} for r, a in zip(rows, answers) if not a["allowed"]]
            rows = [r for r, a in zip(rows, answers) if a["allowed"]]
            if not rows:
                return {"main": {"rows": [], "skipped": skipped, "channel": channel, "needs_attention": 0,
                                 "status": "no drafts", "text": f"No drafts: all {len(skipped)} recipient(s) may not be contacted"}}
        facts = [item_text(row) for row in rows]
    await ensure_llm_quota(ctx.workflow_id)
    drafts: list[dict[str, str]] = []
    usage = {"input_tokens": 0, "output_tokens": 0, "llm_calls": 0}
    for start in range(0, len(facts), DRAFT_BATCH):
        batch = facts[start:start + DRAFT_BATCH]
        body = {"model": str(ctx.param("model")), "temperature": 0.4, "response_format": {"type": "json_object"},
                "messages": build_draft_messages(batch, str(ctx.param("brief")), channel, tone,
                                                 str(ctx.param("sender") or ""))}
        choice, used = await chat_completion(config.get("credential_id"), ctx.param("base_url"), body, ctx.workflow_id)
        for key in usage:
            usage[key] += used.get(key, 0)
        drafts += parse_drafts(choice["message"].get("content") or "", len(batch))
    ctx.usage = usage
    checked = [{**d, "warnings": check_draft(d["body"], d["subject"], f, channel)} for d, f in zip(drafts, facts)]
    attention = sum(1 for d in checked if d["warnings"])
    if single:
        draft = checked[0]
        return {"main": {**draft, "channel": channel, "status": "draft - needs approval",
                         "needs_attention": bool(draft["warnings"]),
                         "text": (f"Subject: {draft['subject']}\n\n" if draft["subject"] else "") + draft["body"]
                                 + ("\n\n⚠ " + "; ".join(draft["warnings"]) if draft["warnings"] else "")}}
    labelled = [{**row, "draft_subject": d["subject"], "draft_body": d["body"], "warnings": "; ".join(d["warnings"])}
                for row, d in zip(rows, checked)]
    return {"main": {"rows": labelled, "skipped": skipped, "channel": channel, "status": "drafts - need approval",
                     "needs_attention": attention,
                     "text": f"{len(checked)} {channel} drafts ready for approval"
                             + (f" ({len(skipped)} skipped: may not be contacted)" if skipped else "")
                             + (f", {attention} need attention (see warnings)" if attention else "")}}


async def _schedule(ctx: NodeContext) -> dict[str, Any]:
    """#11 Schedule & book (exact, no AI): find free slots or plan bookings - proposes only, never books."""
    config = {name: ctx.param(name) for name in ctx.raw_config}
    action = config.get("action") or "find_slots"
    if action == "plan_bookings":
        return {"main": plan_bookings(config)}
    if action != "find_slots":
        raise ValueError("action must be find_slots or plan_bookings.")
    return {"main": find_slots(config)}


_FIELD = re.compile(r"\{([A-Za-z_][A-Za-z0-9_ ]*(?:\.[A-Za-z_][A-Za-z0-9_ ]*)*)\}")
SEVERITY_AS_PRIORITY = {"critical": "urgent", "medium": "normal"}  # a 'Check against rules' severity works as priority


def _field(row: dict[str, Any], name: str) -> Any:
    """{column} or {nested.column} (e.g. {row.test_name} on a rule violation)."""
    value: Any = row
    for part in name.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value
MAX_TASKS = 200


def fill_fields(text: Any, row: dict[str, Any]) -> str:
    """'Chase {invoice_no} for {customer}' + a row -> the row's values; unknown {names} stay as they are."""
    return _FIELD.sub(lambda m: str(_field(row, m.group(1))) if _field(row, m.group(1)) is not None else m.group(0),
                      str(text or ""))


def task_specs(config: dict[str, Any], rows: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """One task per row (texts filled from each row), or a single task when there is no list."""
    specs = []
    for row in rows if rows is not None else [{}]:
        priority = row.get(config.get("priority_field")) if config.get("priority_field") else None
        priority = SEVERITY_AS_PRIORITY.get(str(priority).strip().lower(), priority) if priority else None
        spec = {"title": fill_fields(config.get("title"), row), "details": fill_fields(config.get("details"), row),
                "assignee": fill_fields(config.get("assignee"), row),
                "priority": str(priority or config.get("priority") or "normal").strip().lower(),
                "dedupe_key": fill_fields(config.get("dedupe_key"), row) or None,
                "due_in_days": config.get("due_in_days"),
                "data": {str(k): (v if isinstance(v, (int, float, bool)) or v is None else str(v)[:500])
                         for k, v in list(row.items())[:30]} or None}
        specs.append({k: v for k, v in spec.items() if v not in (None, "")})
    return specs


async def _create_task(ctx: NodeContext) -> dict[str, Any]:
    """'Create task' block / agent tool: adds follow-ups to the Tasks inbox of this run's workspace."""
    config = {name: ctx.param(name) for name in ctx.raw_config}
    configured = ctx.raw_config.get("rows") not in (None, "", [])  # a list was set up: empty means nothing to do
    rows = rows_from(config["rows"]) if config.get("rows") not in (None, "", []) else ([] if configured else None)
    if rows is not None and not rows:
        return {"main": {"created": [], "already_open": [], "text": "Nothing to do - the list is empty."}}
    if rows is not None and len(rows) > MAX_TASKS:
        raise ValueError(f"{len(rows)} tasks is too many for one run (limit {MAX_TASKS}); filter the list first.")
    query = f"?workflow_id={quote(ctx.workflow_id, safe='')}"
    try:
        result = await api_client.call("POST", f"/internal/tasks{query}", json={"tasks": task_specs(config, rows)},
                                       timeout=30)
    except api_client.InternalApiError as error:
        if error.status_code and 400 <= error.status_code < 500:
            raise ValueError(_api_detail(str(error))) from error
        raise
    return {"main": result}


MAX_OCR_PAGES = 30          # per run - each scanned page is one AI call
MAX_DOCUMENT_TEXT = 200_000  # characters returned to the workflow


def _file_ref(value: Any) -> dict[str, Any]:
    """A {"$file": ...} reference, or a plain file id typed from the Files page."""
    if isinstance(value, int) or (isinstance(value, str) and value.strip().isdigit()):
        return {"$file": {"id": int(value)}}
    if not is_file_ref(value):
        raise ValueError('Pick a file: a file id from the Files page, or {{ $json.file }} from an upload or email.')
    return value


def _join_pages(pages: list[documents.Page]) -> str:
    if len(pages) == 1:
        return pages[0].text
    return "\n\n".join(f"--- page {p.number} ---\n{p.text}" for p in pages)


async def _read_document(ctx: NodeContext) -> dict[str, Any]:
    """#2 Read document: text from PDF/Word/scans/faxes; scans read by a vision model; optional field extraction."""
    config = ctx.raw_config
    action = str(ctx.param("action") or "text")
    ref = _file_ref(ctx.param("file"))
    data, mime = await read_file_ref(ref, ctx.workflow_id)
    name = str(ref["$file"].get("name") or "")
    doc = documents.read(data, mime, name, str(ctx.param("ocr") or "auto"))
    warnings = list(doc.warnings)
    has_ai = bool(config.get("credential_id") and ctx.param("model"))
    if action == "extract" and not has_ai:
        raise ValueError("Pulling out fields needs an AI model and its saved key.")
    usage = {"input_tokens": 0, "output_tokens": 0, "llm_calls": 0}

    async def ask(body: dict[str, Any]) -> str:
        choice, used = await chat_completion(config.get("credential_id"), ctx.param("base_url"), body, ctx.workflow_id)
        for key in usage:
            usage[key] += used.get(key, 0)
        return choice["message"].get("content") or ""

    scans = [p for p in doc.pages if p.image_png]
    if scans and not has_ai:
        for page in scans:
            page.method, page.image_png = "ocr_skipped", None
        warnings.append(f"{len(scans)} scanned page(s) were not read - pick an AI model that accepts images")
    elif scans:
        await ensure_llm_quota(ctx.workflow_id)
        model = str(ctx.param("vision_model") or ctx.param("model"))
        for page in scans[MAX_OCR_PAGES:]:
            page.method, page.image_png = "ocr_skipped", None
        if len(scans) > MAX_OCR_PAGES:
            warnings.append(f"only the first {MAX_OCR_PAGES} scanned pages were read ({len(scans)} in the file)")
        for page in scans[:MAX_OCR_PAGES]:
            page.text = (await ask({"model": model, "temperature": 0,
                                    "messages": ocr_messages(documents.data_url(page.image_png))})).strip()
            page.image_png = None
    text = _join_pages(doc.pages)
    unreadable = text.count("[unreadable]")
    if unreadable:
        warnings.append(f"{unreadable} part(s) could not be read - check the original")
    if not text.strip():
        warnings.append("no text found in the document")
    result: dict[str, Any] = {
        "file": name, "kind": doc.kind, "text": text[:MAX_DOCUMENT_TEXT],
        "pages": [{"page": p.number, "method": p.method, "chars": len(p.text)} for p in doc.pages]}
    if len(text) > MAX_DOCUMENT_TEXT:
        warnings.append(f"the text was cut to {MAX_DOCUMENT_TEXT} characters")
    if action == "extract":
        fields = normalise_fields(ctx.param("fields"))
        await ensure_llm_quota(ctx.workflow_id)
        content = await ask({"model": str(ctx.param("model")), "temperature": 0,
                             "response_format": {"type": "json_object"},
                             "messages": extract_messages(text, fields, str(ctx.param("instructions") or ""))})
        values, field_warnings, notes = parse_fields(content, fields, text)
        warnings += field_warnings
        result.update({"fields": values, "values": {k: v["value"] for k, v in values.items()}, "notes": notes})
    if usage["llm_calls"]:
        ctx.usage = usage
    result["warnings"] = warnings
    result["needs_attention"] = bool(warnings)
    return {"main": result}


FHIR_ACTIONS = ("search", "read", "patient_everything", "capabilities")


def _whose_records(rows: list[dict[str, Any]]) -> list[str]:
    """Patient ids in a FHIR result - for the access log (ids only, never values)."""
    ids = {str(r["id"]) if r.get("resource_type") == "Patient" else str(r.get("patient") or "") for r in rows}
    return sorted(i for i in ids if i)


async def _fhir(ctx: NodeContext) -> dict[str, Any]:
    """Health records (FHIR R4), read-only. Rows are flattened, masked per the server key, and every read is
    written to the workspace's audit log before the data is returned."""
    config = {name: ctx.param(name) for name in ctx.raw_config}
    credential_id = config.get("credential_id")
    if not credential_id:
        raise ValueError("Pick the FHIR server (a saved key with its address and sign-in).")
    data = (await fetch_credential(credential_id, ctx.workflow_id)).get("data") or {}
    problems = check_server_settings(data, allow_http=private_fhir_allowed())
    if problems:
        raise ValueError("The FHIR server key needs fixing: " + " ".join(problems))
    action = str(config.get("action") or "search")
    if action not in FHIR_ACTIONS:
        raise ValueError(f"action must be one of {', '.join(FHIR_ACTIONS)}.")
    limit = max(1, min(int(config.get("max_results") or FHIR_DEFAULT_RESULTS), FHIR_MAX_RESULTS))
    client = fhir_client.FhirClient(data, f"fhir:{credential_id}", fhir_url_check() if private_fhir_allowed() else validate_public_http_url,
                                     allow_http=private_fhir_allowed())
    more, resource_type = False, str(config.get("resource_type") or "")
    try:
        if action == "capabilities":
            [statement], _ = await client.search("metadata", [], 1)
            rest = (statement.get("rest") or [{}])[0]
            kinds = sorted(r.get("type") for r in rest.get("resource") or [] if r.get("type"))
            return {"main": {"fhir_version": statement.get("fhirVersion"),
                             "software": (statement.get("software") or {}).get("name"), "resources": kinds,
                             "text": f"Connected: FHIR {statement.get('fhirVersion') or '?'} with {len(kinds)} record types"}}
        if action == "read":
            resource_type = check_resource_type(resource_type)
            resources = [await client.read(resource_type, check_id(config.get("id")))]
        elif action == "patient_everything":
            resource_type = "Patient/$everything"
            resources, more = await client.search(f"Patient/{check_id(config.get('id'))}/$everything", [], limit)
        else:
            resource_type = check_resource_type(resource_type)
            resources, more = await client.search(resource_type, check_params(config.get("params")), limit)
    except fhir_client.FhirError as error:
        if error.status_code == 429 or (error.status_code or 0) >= 500:
            raise  # busy / down: Temporal retries
        raise ValueError(str(error)) from error  # wrong id, no permission, bad key ... - retrying won't help
    except httpx.HTTPError as error:  # network trouble: retried
        raise fhir_client.FhirError(f"Could not reach the EHR: {error}") from error
    rows = [flatten(r) for r in resources]
    masking = validate_masking(data.get("masking"))
    masked = mask_rows(rows, masking) if masking else []
    warnings = []
    result: dict[str, Any] = {"rows": rows, "count": len(rows), "more_available": more, "masked_columns": masked}
    if config.get("include_raw"):
        if masking:
            warnings.append("full FHIR records were not returned because this server key masks fields")
        else:
            result["resources"] = resources
    ids = _whose_records(rows)
    # the access log is written BEFORE the data goes on - no log, no data
    await api_client.call("POST", f"/internal/access-log?workflow_id={quote(ctx.workflow_id, safe='')}", json={
        "source": f"FHIR {client.host}", "action": action, "what": resource_type,
        "columns": sorted({k for r in rows for k in r})[:100], "masked": masked, "rows": len(rows),
        "record_ids": ids[:50], "record_count": len(ids), "requests": client.requests})
    result["warnings"] = warnings
    result["text"] = f"{len(rows)} {resource_type} record(s)" + (" (more available - narrow the search)" if more else "")
    return {"main": result}


async def _update_records(ctx: NodeContext) -> dict[str, Any]:
    """#10 Update records: preview or apply changes to a company database. The API does the checks and the write
    (writable list, approval in this run, unchanged since preview, one transaction, change history)."""
    config = {name: ctx.param(name) for name in ctx.raw_config}
    source_id = config.get("data_source_id")
    if not source_id:
        raise ValueError("Pick the company database to change.")
    rows = config.get("rows") if config.get("rows") not in (None, "", []) else ctx.input
    if isinstance(rows, dict) and isinstance(rows.get("rows"), list):
        rows = rows["rows"]
    body = {"action": config.get("action") or "preview", "operation": config.get("operation") or "update",
            "table": config.get("table"), "rows": rows_from(rows) if rows not in (None, "", []) else [],
            "block_id": str(ctx.node.get("id") or ""), "expected": config.get("expected")}
    query = f"?workflow_id={quote(ctx.workflow_id, safe='')}"
    try:
        result = await api_client.call("POST", f"/internal/data-sources/{int(source_id)}/write{query}", json=body,
                                       timeout=60)
    except api_client.InternalApiError as error:
        if error.status_code and 400 <= error.status_code < 500:  # refused (no approval, changed, not writable ...)
            raise ValueError(_api_detail(str(error))) from error
        raise
    return {"main": result}


async def _summarise(ctx: NodeContext) -> dict[str, Any]:
    """Summarise with sources: AI writes cited statements, exact checks verify every citation."""
    config = ctx.raw_config
    raw = ctx.param("records") if config.get("records") not in (None, "") else ctx.input
    if isinstance(raw, dict) and isinstance(raw.get("rows"), list):
        raw = raw["rows"]
    elif isinstance(raw, dict) and isinstance(raw.get("text"), str):  # e.g. a Read document result
        raw = [{"id": raw.get("file") or "document", "text": raw["text"]}]
    rows = rows_from(raw) if raw not in (None, "", []) else []
    if not rows:
        return {"main": {"statements": [], "gaps": [], "conflicts": [], "text": "Nothing to summarise - no records.",
                         "needs_attention": False}}
    records, left_out = prepare_records(rows, ctx.param("id_field") or None)
    await ensure_llm_quota(ctx.workflow_id)
    body = {"model": str(ctx.param("model")), "temperature": 0, "response_format": {"type": "json_object"},
            "messages": summary_messages(records, str(ctx.param("focus") or ""),
                                         int(ctx.param("max_statements") or 15), str(ctx.param("instructions") or ""))}
    choice, ctx.usage = await chat_completion(config.get("credential_id"), ctx.param("base_url"), body, ctx.workflow_id)
    result = check_statements(choice["message"].get("content") or "", records)
    flagged = sum(1 for s in result["statements"] if not s["verified"])
    warnings = ([f"{flagged} statement(s) could not be verified - check them"] if flagged else []) + (
        [f"{left_out} record(s) were left out (too much text) - filter or narrow the records"] if left_out else [])
    return {"main": {**result, "records_used": len(records), "warnings": warnings,
                     "needs_attention": bool(warnings), "text": render_summary(result)}}


CONSENT_CHANNEL_OF_DRAFT = {"email": "email", "whatsapp": "whatsapp", "sms": "sms", "letter": "letter"}


async def consent_answers(workflow_id: str, contacts: list[Any], channel: str, purpose: str, mode: str) -> list[dict]:
    query = f"?workflow_id={quote(workflow_id, safe='')}"
    result = await api_client.call("POST", f"/internal/consent/check{query}", json={
        "contacts": contacts, "channel": channel, "purpose": purpose, "mode": mode}, timeout=30)
    return result["answers"]


async def _consent(ctx: NodeContext) -> dict[str, Any]:
    """Consent & opt-out: check who may be contacted, record opt-outs/consents, or record STOP/START replies."""
    config = {name: ctx.param(name) for name in ctx.raw_config}
    action = str(config.get("action") or "check")
    channel, purpose = str(config.get("channel") or "any"), str(config.get("purpose") or "service")
    if config.get("contacts"):
        field, rows = "contact", [{"contact": c} for c in config["contacts"]]
    else:
        raw = config.get("rows") if config.get("rows") not in (None, "", []) else ctx.input
        rows = rows_from(raw) if raw not in (None, "", []) else []
        field = str(config.get("contact_field") or "")
        if rows and not field:
            raise ValueError("Say which column holds the email or phone (contact_field).")
    query = f"?workflow_id={quote(ctx.workflow_id, safe='')}"
    if action == "check":
        answers = await consent_answers(ctx.workflow_id, [r.get(field) for r in rows], channel, purpose,
                                        str(config.get("mode") or "opt_out_only"))
        allowed = [r for r, a in zip(rows, answers) if a["allowed"]]
        blocked = [{**r, "blocked_reason": a["reason"]} for r, a in zip(rows, answers) if not a["allowed"]]
        return {"main": {"rows": allowed, "blocked": blocked, "allowed_count": len(allowed),
                         "blocked_count": len(blocked),
                         "text": f"{len(allowed)} may be contacted by {channel}, {len(blocked)} may not"}}
    if action == "record":
        status = str(config.get("status") or "")
        entries = [{"contact": r.get(field), "status": status, "channel": channel, "purpose": config.get("purpose") or "any"}
                   for r in rows]
    elif action == "record_replies":
        message_field = str(config.get("message_field") or "")
        if not message_field:
            raise ValueError("Say which column holds the reply text (message_field).")
        entries = []
        for r in rows:
            status = detect_reply(r.get(message_field))
            if status:
                entries.append({"contact": r.get(field), "status": status, "channel": channel, "purpose": "any",
                                "source": f"replied '{str(r.get(message_field)).strip()[:30]}'"})
    else:
        raise ValueError("action must be check, record or record_replies.")
    saved = []
    if entries:
        try:
            saved = (await api_client.call("POST", f"/internal/consent/record{query}", json={"entries": entries},
                                           timeout=30))["saved"]
        except api_client.InternalApiError as error:
            if error.status_code and 400 <= error.status_code < 500:
                raise ValueError(_api_detail(str(error))) from error
            raise
    opted_out = sum(1 for e in saved if e["status"] == "opted_out")
    return {"main": {"saved": saved, "opted_out": opted_out, "consented": len(saved) - opted_out,
                     "text": f"{opted_out} opt-out(s) and {len(saved) - opted_out} consent(s) recorded"}}


def _api_detail(message: str) -> str:
    """'POST /x failed with 422: {"detail":"..."}' -> just the detail sentence."""
    _, _, tail = message.partition(": ")
    try:
        detail = json.loads(tail).get("detail")
        return detail if isinstance(detail, str) else message
    except (ValueError, AttributeError):
        return message


DEFAULT_LLM_BASE_URL = "https://api.openai.com/v1"
LLM_TIMEOUT_SECONDS = 60


def _llm_client() -> httpx.AsyncClient:
    """Factory so tests can swap in a mock transport."""
    return httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS, follow_redirects=False, trust_env=False)


async def ensure_llm_quota(workflow_id: str) -> None:
    """Cluster 13: stop before spending tokens the workspace no longer has (non-retryable)."""
    if not workflow_id or not api_client.is_configured():
        return
    try:
        verdict = await api_client.call("GET", f"/internal/quota/llm?workflow_id={workflow_id}")
    except api_client.InternalApiError as error:  # quota service down: allow, but say so
        log.warning("LLM quota check unavailable: %s", error)
        return
    if verdict and not verdict.get("allowed", True):
        raise ApplicationError(verdict.get("reason") or "LLM quota exceeded.", type="QuotaExceeded", non_retryable=True)


class LLMProviderError(RuntimeError):
    """Transient provider failure (429 / 5xx / network) - Temporal may retry it."""


def llm_auth_headers(data: dict[str, Any], api_key: str) -> dict[str, str]:
    """How the provider wants the key. Most OpenAI-compatible APIs (OpenAI, Groq, AWS Bedrock's OpenAI-compatible
    endpoint) take a Bearer token; Azure OpenAI takes it in an 'api-key' header. Set "provider": "azure_openai" in
    the saved key, with base_url like https://<resource>.openai.azure.com/openai/v1."""
    if str(data.get("provider") or "").lower() == "azure_openai":
        return {"api-key": api_key}
    return {"Authorization": f"Bearer {api_key}"}


def is_daily_limit(text: str) -> bool:
    """A provider's 'used up for today' answer (tokens or requests per day) - waiting a minute won't help."""
    lower = text.lower()
    return "per day" in lower or "(tpd)" in lower or "(rpd)" in lower or "daily" in lower


# Model hosts a block may name when its saved key has no base_url of its own. Extend with LLM_ALLOWED_HOSTS
# (comma-separated host names; "*.example.com" matches sub-domains). Review finding M1, 14 Nov 2026.
DEFAULT_LLM_ALLOWED_HOSTS = ("api.openai.com", "api.anthropic.com", "api.groq.com", "openrouter.ai",
                             "generativelanguage.googleapis.com", "api.mistral.ai", "*.openai.azure.com")


def _host(url: str) -> str:
    from urllib.parse import urlparse

    return (urlparse(url).hostname or "").lower()


def _host_allowed(host: str, patterns: list[str]) -> bool:
    for pattern in patterns:
        pattern = pattern.strip().lower()
        if pattern.startswith("*.") and host.endswith(pattern[1:]):
            return True
        if host == pattern:
            return True
    return False


# Key prefixes that name their provider (public, documented formats) -> that provider's OpenAI-compatible address.
_KEY_PREFIX_URLS = (("gsk_", "https://api.groq.com/openai/v1"), ("sk-or-", "https://openrouter.ai/api/v1"))


def provider_url_from_key(credential_data: dict[str, Any]) -> str | None:
    """The provider's address judged from the saved key (e.g. Groq keys start with gsk_); None when unknown."""
    key = str(credential_data.get("api_key") or credential_data.get("token") or credential_data.get("value") or "")
    return next((url for prefix, url in _KEY_PREFIX_URLS if key.startswith(prefix)), None)


def resolve_llm_base_url(block_base_url: Any, credential_data: dict[str, Any]) -> str:
    """Where to send a saved model key. The key's own base_url wins; a block may not send the key elsewhere.

    Before this check a builder could set a block's base_url to any public server and receive the saved API key
    in the Authorization header (key exfiltration).
    """
    import os

    key_url = str(credential_data.get("base_url") or "").strip().rstrip("/")
    block_url = str(block_base_url or "").strip().rstrip("/")
    if key_url:
        if block_url and _host(block_url) != _host(key_url):
            raise ValueError("This block's base_url points to a different server than its saved key allows. "
                             "Remove the block's base_url, or save a key for that server.")
        return key_url
    if not block_url:
        # no address anywhere: recognise the provider from the key itself, so a Groq key is never sent to OpenAI
        return provider_url_from_key(credential_data) or DEFAULT_LLM_BASE_URL
    extra = [h for h in os.getenv("LLM_ALLOWED_HOSTS", "").split(",") if h.strip()]
    if not _host_allowed(_host(block_url), list(DEFAULT_LLM_ALLOWED_HOSTS) + extra):
        raise ValueError(f"The model server {_host(block_url)!r} is not allowed. Save its address in the key "
                         "(base_url) or ask an admin to add it to LLM_ALLOWED_HOSTS.")
    return block_url


async def chat_completion(credential_id: Any, base_url: Any, body: dict[str, Any],
                          workflow_id: str = "") -> tuple[dict[str, Any], dict[str, Any]]:
    """POST one chat-completions request. Returns (first choice, usage).

    The API key is fetched from the vault here, inside the activity, so it never
    appears in Temporal workflow history.
    """
    if not credential_id:
        raise ValueError("A credential_id with the provider API key is required.")
    credential = await fetch_credential(credential_id, workflow_id)
    data: dict[str, Any] = credential.get("data") or {}
    api_key = data.get("api_key") or data.get("token") or data.get("access_token") or data.get("value")
    if not api_key:
        raise ValueError("The LLM credential has no api_key.")

    if is_claude_key(data):   # native Claude (Anthropic SDK) - same answer shape for every block (gap 8a)
        claude_root = str(data.get("base_url") or "https://api.anthropic.com").rstrip("/")
        await validate_public_http_url(claude_root + "/v1/messages")
        try:
            return await claude_chat(api_key, claude_root, body)
        except RetryableClaudeError as error:
            raise LLMProviderError(str(error)) from error
    url = f"{resolve_llm_base_url(base_url, data)}/chat/completions"
    import os

    from agentforge_core.model_hosts import is_private_model

    if not is_private_model(url, os.getenv("PRIVATE_MODEL_URLS", "")):   # admin-approved private model server
        await validate_public_http_url(url)
    # free AI plans limit each MODEL per day: the saved key may list "fallback_models" to use when one is used up
    fallbacks = [m for m in data.get("fallback_models") or [] if isinstance(m, str) and m != body.get("model")]
    try:
        async with _llm_client() as client:
            response = await client.post(url, json=body, headers=llm_auth_headers(data, api_key))
            for model in fallbacks:
                if not (response.status_code == 429 and is_daily_limit(response.text)):
                    break
                body = {**body, "model": model}
                response = await client.post(url, json=body, headers=llm_auth_headers(data, api_key))
    except httpx.HTTPError as error:
        raise LLMProviderError(f"LLM request failed: {error}") from error
    if response.status_code == 429 or response.status_code >= 500:
        raise LLMProviderError(f"LLM provider returned {response.status_code}: {response.text[:300]}")
    if response.status_code == 400 and "tool_use_failed" in response.text:
        # the model wrote a malformed tool call (e.g. Groq gpt-oss calling a 'commentary' tool) - a generation
        # glitch, not a bad request: asking again usually works, so let Temporal retry it
        raise LLMProviderError(f"The AI wrote a malformed tool call; trying again: {response.text[:200]}")
    if response.status_code >= 400:
        raise ValueError(f"LLM provider rejected the request ({response.status_code}): {response.text[:300]}")
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise ValueError("LLM response exceeded the 1 MB limit.")
    try:
        payload = response.json()
        choice = payload["choices"][0]
        choice["message"]  # noqa: B018 - shape check
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise ValueError("LLM provider returned an unexpected response shape.") from error
    raw_usage = payload.get("usage") or {}
    usage = {
        "input_tokens": int(raw_usage.get("prompt_tokens") or 0),
        "output_tokens": int(raw_usage.get("completion_tokens") or 0),
        "llm_calls": 1,
    }
    choice.setdefault("model", payload.get("model", body.get("model")))
    return choice, usage


def _sampling(config: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    for key in ("temperature", "max_tokens"):
        if config.get(key) is not None:
            body[key] = config[key]
    if config.get("json_output"):
        body["response_format"] = {"type": "json_object"}
    return body


async def _llm(ctx: NodeContext) -> dict[str, Any]:
    """LLM node: one chat-completions call to an OpenAI-compatible endpoint."""
    config = ctx.raw_config
    messages = []
    system = ctx.param("system")
    if system:
        messages.append({"role": "system", "content": str(system)})
    messages.append({"role": "user", "content": str(ctx.param("prompt", ""))})
    rendered = {k: ctx.param(k) for k in ("temperature", "max_tokens") if config.get(k) is not None}
    body = _sampling({**rendered, "json_output": config.get("json_output")}, {"model": str(ctx.param("model")), "messages": messages})
    await ensure_llm_quota(ctx.workflow_id)
    choice, ctx.usage = await chat_completion(config.get("credential_id"), ctx.param("base_url"), body, ctx.workflow_id)
    text = choice["message"].get("content") or ""
    result: dict[str, Any] = {
        "text": text,
        "model": choice["model"],
        "finish_reason": choice.get("finish_reason"),
        "usage": ctx.usage,
    }
    if config.get("json_output"):
        try:
            result["json"] = json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError(f"LLM did not return valid JSON: {error}") from error
    return {"main": result}


for _type in ("start", "trigger", "manual_trigger", "webhook_trigger", "schedule_trigger",
              "chat_trigger", "end", "output", "noop"):
    register_node_executor(_type, _passthrough)
register_node_executor("template", _template)
register_node_executor("knowledge", _knowledge)
register_node_executor("objects", _objects)
register_node_executor("set", _set)
register_node_executor("if", _if)
register_node_executor("switch", _switch)
register_node_executor("merge", _merge)
register_node_executor("http", _http)
register_node_executor("llm", _llm)
register_node_executor("database", _database)
register_node_executor("clean_table", _clean_table)
register_node_executor("reconcile", _reconcile)
register_node_executor("check_rules", _check_rules)
register_node_executor("classify", _classify)
register_node_executor("draft_message", _draft_message)
register_node_executor("schedule", _schedule)
register_node_executor("create_task", _create_task)
register_node_executor("read_document", _read_document)
register_node_executor("fhir", _fhir)
register_node_executor("update_records", _update_records)
register_node_executor("summarise", _summarise)
register_node_executor("consent", _consent)
for _connector_spec in list_connectors():
    register_node_executor(_connector_spec.id, _connector)


# --------------------------------------------------------------------------- #
# Activities
# --------------------------------------------------------------------------- #


@activity.defn
async def execute_node(request: dict[str, Any]) -> dict[str, Any]:
    """Run one node with its resolved inputs; returns outputs and timing."""
    ctx = NodeContext(request)
    started = time.perf_counter()
    log.info("node %s (%s) started", ctx.node.get("id"), ctx.node.get("type"),
             extra={"request_id": (request.get("run") or {}).get("request_id"), "workflow_id": ctx.workflow_id,
                    "node_id": ctx.node.get("id")})
    try:
        executor = get_node_executor(ctx.node["type"])
        outputs = await executor(ctx)
    except (ExpressionError, ValueError, KeyError, TypeError) as error:
        # Configuration/data errors will not fix themselves on retry.
        raise ApplicationError(str(error), type=type(error).__name__, non_retryable=True) from error
    result = {"outputs": outputs, "duration_ms": round((time.perf_counter() - started) * 1000, 2)}
    if ctx.usage:
        result["usage"] = ctx.usage
    return result


@activity.defn
async def llm_chat(request: dict[str, Any]) -> dict[str, Any]:
    """One step of an agent loop: send the conversation + tool definitions, get the next message.

    request: {"credential_id", "base_url", "model", "messages", "tools", "temperature", "max_tokens", "json_output"}
    """
    body: dict[str, Any] = {"model": request["model"], "messages": request["messages"]}
    if request.get("tools"):
        body["tools"] = request["tools"]
    _sampling(request, body)
    await ensure_llm_quota(request.get("workflow_id", ""))
    try:
        choice, usage = await chat_completion(request.get("credential_id"), request.get("base_url"), body,
                                              request.get("workflow_id", ""))
    except ValueError as error:
        raise ApplicationError(str(error), type="ValueError", non_retryable=True) from error
    message = choice["message"]
    return {
        "message": {k: message[k] for k in ("role", "content", "tool_calls") if message.get(k) is not None},
        "finish_reason": choice.get("finish_reason"),
        "model": choice["model"],
        "usage": usage,
    }


@activity.defn
async def load_memory(key: str, limit: int) -> dict[str, Any]:
    """{"summary", "covers_until", "messages": [{id, role, content}]} of a conversation, via the API."""
    result = await api_client.call("GET", f"/internal/memory/{key}?limit={int(limit)}")
    return {"summary": result.get("summary"), "covers_until": result.get("covers_until", 0),
            "messages": result.get("messages") or []}


@activity.defn
async def save_memory(key: str, messages: list[dict[str, Any]], meta: dict[str, Any] | None = None) -> None:
    """Append this run's user message + agent answer to the conversation."""
    await api_client.call("POST", f"/internal/memory/{key}", json={"messages": messages, "meta": meta or {}})


@activity.defn
async def save_summary(key: str, content: str, covers_until: int, meta: dict[str, Any] | None = None) -> None:
    """Store the new running summary (replaces every message with id <= covers_until)."""
    await api_client.call("POST", f"/internal/memory/{key}/summary",
                          json={"content": content, "covers_until": covers_until, "meta": meta or {}})


@activity.defn
async def emit_events(workflow_id: str, source: str, events: list[dict[str, Any]]) -> None:
    """Deliver run events right away (live view) without sending the whole run state."""
    if not api_client.is_configured():
        return
    try:
        await api_client.call("POST", f"/internal/runs/{workflow_id}/events", json={"source": source, "events": events})
    except api_client.InternalApiError as error:
        if error.status_code == 404:  # no run row: nothing to attach the events to
            return
        raise


@activity.defn
async def checkpoint_state(workflow_id: str, state: dict[str, Any]) -> None:
    """Persist run state to Postgres (through the API) so it survives crashes and can be inspected."""
    if not api_client.is_configured():
        log.warning("INTERNAL_API_TOKEN not set; skipping checkpoint for %s", workflow_id)
        return
    try:
        await api_client.call("POST", f"/internal/runs/{workflow_id}/checkpoint", json=state)
    except api_client.InternalApiError as error:
        if error.status_code == 404:  # no run row (e.g. started outside the API): retrying cannot help
            log.warning("No run row for %s; checkpoint dropped", workflow_id)
            return
        raise


@activity.defn
async def fire_schedule_trigger(trigger_id: int) -> dict[str, Any]:
    """Called when a Temporal Schedule fires: asks the API to start a run of the published graph."""
    return await api_client.call("POST", f"/internal/triggers/{trigger_id}/fire", json={})


# ---------------------------------------------------------------- Route to agent (front desk)

@activity.defn
async def route_pick(request: dict[str, Any]) -> dict[str, Any]:
    """Candidates come from the API (this workspace's published agents); the AI picks one; the code checks the pick.
    Returns router_pick()'s verdict plus the candidate names and usage."""
    workflow_id = str(request.get("workflow_id") or "")
    config = request.get("config") or {}
    tags = config.get("tags") if isinstance(config.get("tags"), list) else []
    query = f"?workflow_id={quote(workflow_id, safe='')}&tags={quote(','.join(tags), safe='')}"
    try:
        found = await api_client.call("GET", f"/internal/router/candidates{query}", timeout=30)
    except api_client.InternalApiError as error:
        raise ApplicationError(f"Could not read the agent registry: {error}", non_retryable=True) from error
    candidates = (found or {}).get("candidates") or []
    names = [c.get("name") for c in candidates]
    if not candidates:
        return {**router_pick("", []), "candidates": names, "usage": {}}
    await ensure_llm_quota(workflow_id)
    body = {"model": str(config.get("model")), "temperature": 0, "response_format": {"type": "json_object"},
            "messages": router_messages(str(request.get("text") or ""), candidates, str(config.get("instructions") or ""))}
    choice, usage = await chat_completion(config.get("credential_id"), config.get("base_url"), body, workflow_id)
    verdict = router_pick(choice["message"].get("content") or "", candidates, str(config.get("min_confidence") or "medium"))
    return {**verdict, "candidates": names, "usage": usage}


@activity.defn
async def router_prepare(request: dict[str, Any]) -> dict[str, Any]:
    """Asks the API to re-check the pick and prepare the chosen agent's run (every normal run check)."""
    workflow_id = str(request.get("workflow_id") or "")
    try:
        return await api_client.call("POST", f"/internal/router/prepare?workflow_id={quote(workflow_id, safe='')}",
                                     json=request.get("body") or {}, timeout=60)
    except api_client.InternalApiError as error:
        raise ApplicationError(f"The chosen agent could not be started: {error}", non_retryable=True) from error


# ---------------------------------------------------------------- MCP connectors (gap 8b)

async def _mcp_server(credential_id: Any, workflow_id: str) -> tuple[str, str | None]:
    credential = await fetch_credential(credential_id, workflow_id)
    data = credential.get("data") or {}
    url = str(data.get("url") or data.get("base_url") or "").strip()
    if not url:
        raise ValueError("The saved MCP server key has no url.")
    return url, (data.get("token") or data.get("api_key") or None)


@activity.defn
async def mcp_list_tools(request: dict[str, Any]) -> dict[str, Any]:
    """For each MCP tool of an agent: the server's READ-ONLY tools it may use, as function definitions."""
    from agentforge_core.mcp import function_name, offered_tools
    from mcp_client import McpError, McpSession

    workflow_id = str(request.get("workflow_id") or "")
    functions, notes = [], []
    for entry in request.get("tools") or []:
        config = entry.get("config") or {}
        try:
            url, token = await _mcp_server(config.get("credential_id"), workflow_id)
            async with McpSession(url, token) as session:
                server_tools = await session.list_tools()
        except (McpError, ValueError, api_client.InternalApiError) as error:
            notes.append(f"{entry.get('name')}: {error}")
            continue
        offered, hidden = offered_tools(server_tools, config.get("tools"))
        notes += [f"{entry.get('name')}: hid {h}" for h in hidden]
        for tool in offered:
            functions.append({
                "name": function_name(entry["name"], tool["name"]),
                "description": f"[{entry['name']} via MCP, read-only] " + str(tool.get("description") or tool["name"])[:900],
                "parameters": tool.get("inputSchema") or {"type": "object", "properties": {}},
                "node": {"type": "mcp", "config": {"credential_id": config.get("credential_id"), "tool": tool["name"]}},
            })
    return {"functions": functions, "notes": notes}


async def _mcp_call(ctx: NodeContext) -> dict[str, Any]:
    """One MCP tool call for an agent. The answer is outside data: it is marked as such for the model."""
    from agentforge_core.mcp import UNTRUSTED_NOTE
    from mcp_client import McpError, McpSession

    config = ctx.raw_config
    tool = str(config.get("tool") or "")
    if not tool:
        raise ValueError("This MCP tool has no server tool name.")
    arguments = config.get("arguments") if isinstance(config.get("arguments"), dict) else {}
    url, token = await _mcp_server(config.get("credential_id"), ctx.workflow_id)
    try:
        async with McpSession(url, token) as session:
            result = await session.call_tool(tool, arguments)
    except McpError as error:
        raise ValueError(str(error)) from error
    return {"main": {"tool": tool, "is_error": result["is_error"], "note": UNTRUSTED_NOTE,
                     "text": result["text"], **({"structured": result["structured"]} if "structured" in result else {})}}


register_node_executor("mcp", _mcp_call)
