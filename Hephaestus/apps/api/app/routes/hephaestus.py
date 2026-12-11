from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session
from starlette.responses import StreamingResponse

from .. import hephaestus
from ..deps import current_user_id, get_db
from ..rate_limiter import enforce_limit, rate_limit
from ..schemas import (
    HephaestusEditRequest,
    HephaestusExplainRequest,
    HephaestusFixRunRequest,
    HephaestusGenerateRequest,
    HephaestusPatchRequest,
    HephaestusRequest,
    HephaestusResponse,
)
from ..services.authz import list_workspaces_for_user
from ..services.permissions import role_has
from ..services.common import Forbidden, ServiceError
from ..services.runs import get_run


async def require_builder(user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)) -> int | None:
    """Hephaestus calls a paid AI model, so only signed-in builders may use it.

    current_user_id already answers 401 to anonymous callers when AUTH_REQUIRED=true. A signed-in user also needs
    the editor or owner role in at least one workspace, and gets a per-user limit on top of the per-IP one.
    """
    if user_id is None:
        return None  # single-user development mode (AUTH_REQUIRED=false)
    if not any(role_has(ws, role, "build.agents.edit") for ws, role in list_workspaces_for_user(db, user_id)):
        raise Forbidden("Hephaestus is for people who build workflows (editor or owner of a workspace).")
    await enforce_limit(f"user:{user_id}", "hephaestus", max_requests=30, window_seconds=60)
    return user_id


router = APIRouter(prefix="/hephaestus", tags=["hephaestus"], dependencies=[Depends(require_builder)])
_limit = [Depends(rate_limit(max_requests=20, window_seconds=60))]


@router.post("/suggest", response_model=HephaestusResponse, dependencies=_limit)
async def hephaestus_suggest(payload: HephaestusRequest):
    return HephaestusResponse(content=await hephaestus.suggest_graph(payload.prompt, payload.graph))


@router.post("/stream", dependencies=_limit)
async def hephaestus_stream(payload: HephaestusRequest):
    return StreamingResponse(
        hephaestus.stream_suggest_graph(payload.prompt, payload.graph),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.post("/generate", dependencies=_limit)
async def hephaestus_generate(payload: HephaestusGenerateRequest):
    """Generate a graph that is guaranteed to compile (self-repair loop)."""
    return await hephaestus.generate_valid_graph(payload.prompt)


@router.post("/edit", dependencies=_limit)
async def hephaestus_edit(payload: HephaestusEditRequest):
    return await hephaestus.edit_graph_from_prompt(
        payload.definition, payload.instruction, selected_node_id=payload.selected_node_id
    )


@router.post("/apply-patch")
def hephaestus_apply_patch(payload: HephaestusPatchRequest):
    try:
        definition = hephaestus.apply_graph_patch(payload.definition, payload.patch)
    except (hephaestus.HephaestusError, KeyError, TypeError) as error:
        raise ServiceError(f"Patch could not be applied: {error}", 422) from error
    return {"definition": definition, "errors": hephaestus.validate_generated_graph(definition)}


@router.post("/explain", dependencies=_limit)
async def hephaestus_explain(payload: HephaestusExplainRequest):
    return {"explanation": await hephaestus.explain_node(payload.definition, payload.node_id)}


@router.post("/fix-run", dependencies=_limit)
async def hephaestus_fix_run(payload: HephaestusFixRunRequest, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    run = get_run(db, user_id, payload.graph_id, payload.run_id)
    if run.status != "failed":
        raise ServiceError("Only failed runs can be diagnosed.", 409)
    return await hephaestus.fix_failed_run(run.graph.definition, run.state, run.error)


@router.post("/validate")
def hephaestus_validate(definition: dict = Body(..., embed=True)):
    """Body: {"definition": {...}} - runs the compiler on a (generated) graph."""
    errors = hephaestus.validate_generated_graph(definition)
    return {"valid": not errors, "errors": errors}


# ---------------------------------------------------------------- model gateway for the editor assistant (gap 4)
# The web editor's assistant used to call Groq itself (finding H2: no audit, no token count, the key in the web
# container). Every call now comes here: signed-in builder, the workspace's token limits checked first, the key stays
# in the API, the call is audited (model only - never the prompt) and its tokens count toward the workspace's limits.

ASSISTANT_MAX_TOKENS = 4000


def _assistant_workspace(db: Session, user_id: int | None, graph_id: object, workspace_id: object) -> int:
    from ..models import GraphRecord

    places = {ws.id: role for ws, role in list_workspaces_for_user(db, user_id)} if user_id is not None else {}
    try:
        graph = db.get(GraphRecord, int(graph_id)) if graph_id not in (None, "") else None
    except (TypeError, ValueError):
        graph = None
    wanted = graph.workspace_id if graph is not None else workspace_id
    if wanted not in (None, ""):
        try:
            wanted = int(wanted)
        except (TypeError, ValueError):
            wanted = None
        if user_id is None or (wanted in places and role_has(wanted, places[wanted], "build.agents.edit")):
            if wanted is not None:
                return wanted
        raise Forbidden("You can't use the assistant in that workspace.")
    for ws, role in places.items():
        if role_has(ws, role, "build.agents.edit"):
            return ws
    raise Forbidden("The assistant needs a workspace where you build workflows.")


@router.post("/llm", dependencies=_limit)
async def assistant_llm(request: Request, body: dict = Body(...), user_id: int | None = Depends(current_user_id),
                        db: Session = Depends(get_db)):
    """Body {"payload": <chat-completions body>, "graph_id"?, "workspace_id"?}. Returns the provider's answer (JSON or
    the same SSE stream), status codes passed through so the editor can show its own friendly messages."""
    import json

    import httpx
    from starlette.responses import JSONResponse

    from ..services import ai_usage
    from ..services.audit import audit

    payload = body.get("payload")
    if not isinstance(payload, dict) or not isinstance(payload.get("messages"), list):
        raise ServiceError("payload must be a chat-completions body with messages.", 422)
    provider = hephaestus._provider()
    if provider is None:
        raise ServiceError("The assistant has no AI key: set GROQ_API_KEY (or HEPHAESTUS_API_URL/KEY) for the API.", 503)
    url, default_model, headers = provider
    workspace_id = _assistant_workspace(db, user_id, body.get("graph_id"), body.get("workspace_id"))
    ai_usage.check_quota(db, workspace_id)
    payload = {**payload, "model": str(payload.get("model") or default_model),
               "max_tokens": min(int(payload.get("max_tokens") or ASSISTANT_MAX_TOKENS), ASSISTANT_MAX_TOKENS)}
    model = payload["model"]
    audit(request, db, "assistant.call", resource_type="workspace", resource_id=workspace_id, workspace_id=workspace_id,
          details={"model": model, "stream": bool(payload.get("stream"))})
    from ..services.claude_chat import PROVIDER as CLAUDE, ClaudeStream, complete

    if url == CLAUDE:   # native Claude (gap 8a): same answer shape as before, so the editor needs no change
        if not payload.get("stream"):
            status, data = await complete(headers["x-api-key"], payload, headers.get("base_url"))
            if status == 200:
                ai_usage.record(db, workspace_id, user_id, "assistant", model, data.get("usage"))
            return JSONResponse(data, status_code=status)
        claude = ClaudeStream(headers["x-api-key"], payload, headers.get("base_url"))
        failed = await claude.open()
        if failed:
            return JSONResponse(failed[1], status_code=failed[0])

        async def relay_claude():
            try:
                async for line in claude.lines():
                    yield (line + "\n\n").encode()
            finally:
                from ..db import SessionLocal

                with SessionLocal() as session:
                    ai_usage.record(session, workspace_id, user_id, "assistant", model, claude.usage)

        return StreamingResponse(relay_claude(), media_type="text/event-stream")
    if not payload.get("stream"):
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(url, headers=headers, json=payload)
        data = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
        if response.status_code == 200:
            ai_usage.record(db, workspace_id, user_id, "assistant", model, data.get("usage"))
        return JSONResponse(data or {"error": {"message": response.text[:500]}}, status_code=response.status_code,
                            headers={k: v for k, v in response.headers.items() if k.lower() == "retry-after"})

    payload["stream_options"] = {"include_usage": True}   # the last chunk carries the token counts
    client = httpx.AsyncClient(timeout=httpx.Timeout(60, read=120))
    upstream = await client.send(client.build_request("POST", url, headers=headers, json=payload), stream=True)
    if upstream.status_code != 200:
        text = (await upstream.aread()).decode(errors="replace")
        await upstream.aclose()
        await client.aclose()
        try:
            data = json.loads(text)
        except ValueError:
            data = {"error": {"message": text[:500]}}
        return JSONResponse(data, status_code=upstream.status_code,
                            headers={k: v for k, v in upstream.headers.items() if k.lower() == "retry-after"})

    async def relay():
        usage = None
        try:
            async for line in upstream.aiter_lines():
                if line.startswith("data:") and '"usage"' in line:
                    try:
                        usage = json.loads(line[5:].strip()).get("usage") or usage
                    except ValueError:
                        pass
                yield (line + "\n").encode()
        finally:
            await upstream.aclose()
            await client.aclose()
            from ..db import SessionLocal

            with SessionLocal() as session:   # the request's session may be gone by now
                ai_usage.record(session, workspace_id, user_id, "assistant", model, usage)

    return StreamingResponse(relay(), media_type="text/event-stream")
