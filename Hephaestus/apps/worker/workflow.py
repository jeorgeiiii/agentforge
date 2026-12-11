"""Cluster 6 - Execution engine (Temporal workflows).

``RunGraphWorkflow`` executes a compiled IR superstep by superstep: nodes in the
same superstep run in parallel, IF/Switch outputs decide which downstream nodes
are active, and the run state is checkpointed to Postgres after every step.
"""

import asyncio
import json
from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError, ChildWorkflowError

with workflow.unsafe.imports_passed_through():
    from activities import (checkpoint_state, emit_events, execute_node, fire_schedule_trigger, llm_chat,
                            load_memory, mcp_list_tools, route_pick, router_prepare, save_memory, save_summary)
    from agentforge_core.memory import (DEFAULT_KEEP_RECENT, DEFAULT_MAX_TOKENS, estimate_tokens, memory_key,
                                        redact_pii, summary_request, trim_to_token_budget)
    from agentforge_core.builtin_nodes import MAX_AGENT_DEPTH  # supervisor -> worker -> sub-worker
    from agentforge_core.agent_rules import (AGENT_WRITE_TOOL_TYPES, NO_AI_SQL_MESSAGE, READ_ONLY_MESSAGE,
                                             is_ai_sql_tool)  # agents only read, never write queries
    from agentforge_core.ai_blocks import ROUTER_REFUSAL
    from agentforge_core.citations import INSTRUCTION as CITE_INSTRUCTION, check as check_citations, records_read
    from agentforge_core.connectors import (get_connector, is_connector, merge_tool_arguments, tool_config_errors,
                                            tool_description, tool_parameters)
    from agentforge_core.expressions import ExpressionError, build_expression_context, render_parameter
    from agentforge_core.skills import (SKILL_TOOL, instructions as skill_instructions, read as read_skill,
                                        tool_definition as skill_tool_definition)
    from agentforge_core.safety import (BLOCKED_INPUT, HELD_OUTPUT as SAFETY_HELD, INJECTION_THRESHOLD,
                                        PROMPT_GUARD_MODEL, SAFEGUARD_MODEL, chunks as safety_chunks,
                                        fingerprint as safety_fingerprint, guard_score, hard_leak, injection_signals,
                                        leak_signals, mark as safety_mark, moderator_messages, moderator_verdict,
                                        settings as safety_settings, tool_direction)
    from agentforge_core.runtime import (
        final_output,
        new_run_state,
        node_outputs_for_context,
        primary_output,
        resolve_inputs_for_node,
    )

NODE_TIMEOUT = timedelta(seconds=45)
DEFAULT_AGENT_STEPS = 8
MAX_TOOL_RESULT_CHARS = 20_000
# per-request size for agents on Groq when the agent sets none (free plan: 8,000 tokens per request and per minute)
GROQ_DEFAULT_CONTEXT_BUDGET = 6_500
DEFAULT_MEMORY_WINDOW = 10  # messages loaded for memory type "window"
MAX_MEMORY_BUFFER = 200     # cap for memory type "buffer"
CHECKPOINT_TIMEOUT = timedelta(seconds=5)
CHECKPOINT_INTERVAL = timedelta(seconds=1)  # max one progress save per second per run
EVENT_FLUSH_INTERVAL = timedelta(milliseconds=250)  # live events: at most 4 sends per second per producer
MAX_PARALLEL = 10


def _error_message(error: BaseException) -> str:
    cause = error
    while isinstance(cause, (ActivityError, ChildWorkflowError)) and cause.cause:  # unwrap to the real error
        cause = cause.cause
    return getattr(cause, "message", None) or str(cause)


class EventOutbox:
    """Buffers run events and delivers them to the API.

    ``source`` is "" for the run itself and the child workflow id for a sub-agent,
    so every producer has its own seq space; the API de-duplicates on
    (run, source, seq), which makes redelivery after a failure safe.
    """

    def __init__(self, run_workflow_id: str, source: str = "") -> None:
        self.run_workflow_id = run_workflow_id
        self.source = source
        self.pending: list[dict[str, Any]] = []
        self.seq = 0
        self._last_flush = None

    def add(self, type_: str, node_id: str | None = None, at: str | None = None, **data: Any) -> None:
        self.seq += 1
        self.pending.append({"seq": self.seq, "type": type_, "node_id": node_id,
                             "at": at or workflow.now().isoformat(), "data": data})

    def mark_delivered(self, sent: list[dict[str, Any]]) -> None:
        done = {e["seq"] for e in sent}
        self.pending = [e for e in self.pending if e["seq"] not in done]

    async def flush(self, *, force: bool = False) -> bool:
        """Send pending events now (throttled unless forced). Returns True if nothing is left."""
        if not self.pending:
            return True
        now = workflow.now()
        if not force and self._last_flush and now - self._last_flush < EVENT_FLUSH_INTERVAL:
            return False
        self._last_flush = now
        sending = list(self.pending)
        try:
            await workflow.execute_activity(
                emit_events, args=[self.run_workflow_id, self.source, sending],
                start_to_close_timeout=timedelta(seconds=5),
                retry_policy=RetryPolicy(maximum_attempts=3 if force else 1),
            )
        except ActivityError as error:
            workflow.logger.warning("Event flush failed (will retry later): %s", _error_message(error))
            return False
        self.mark_delivered(sending)
        return not self.pending


@workflow.defn(name="RunGraphWorkflow")
class RunGraphWorkflow:
    def __init__(self) -> None:
        self._state: dict[str, Any] = new_run_state()
        self._approvals: dict[str, dict[str, Any]] = {}
        self._workflow_id = ""
        self._last_checkpoint = None
        self._outbox: EventOutbox | None = None

    def _emit(self, type_: str, node_id: str | None = None, at: str | None = None, **data: Any) -> None:
        """Record a run event; delivered with the next checkpoint or live flush."""
        self._outbox.add(type_, node_id, at, **data)

    # ----- signals & queries ---------------------------------------------
    @workflow.signal(name="approval")
    def resume_run_with_signal(self, decision: dict[str, Any]) -> None:
        """Human-in-the-loop decision: {"node_id", "approved": bool, "comment", "user_id"}."""
        self._approvals[str(decision.get("node_id"))] = decision

    @workflow.query(name="state")
    def get_state(self) -> dict[str, Any]:
        return self._state

    # ----- main loop -------------------------------------------------------
    @workflow.run
    async def execute_graph_workflow(self, payload: dict[str, Any]) -> dict[str, Any]:
        ir: dict[str, Any] = payload["ir"]
        run_input = payload.get("input", {})
        meta = payload.get("run", {})
        self._workflow_id = workflow.info().workflow_id
        self._outbox = EventOutbox(self._workflow_id)
        if payload.get("checkpoint"):  # resuming / retrying from a saved state
            self._state = payload["checkpoint"]
            self._state["status"] = "running"
            # failed nodes are retried
            for info in self._state.get("nodes", {}).values():
                if info.get("status") == "failed":
                    info["status"] = "pending"

        try:
            # No save at start: the API already marked the run 'running'.
            self._last_checkpoint = workflow.now()
            if "seq" in self._state:  # resumed run: keep event numbering monotonic
                self._outbox.seq = int(self._state.get("event_seq", 0))
            self._emit("run.started", nodes=len(ir["order"]), resumed=bool(payload.get("checkpoint")))
            for index in range(self._state.get("superstep", 0), len(ir["supersteps"])):
                await self.execute_superstep(ir, ir["supersteps"][index], run_input, meta)
                self._state["superstep"] = index + 1
                await self._checkpoint()  # throttled
            self._state["status"] = "success"
            self._state["output"] = final_output(ir, self._state)
        except asyncio.CancelledError:
            self._state["status"] = "cancelled"
            self._emit("run.finished", status="cancelled", usage=self._state.get("usage"))
            await self._checkpoint(final=True)
            raise
        except _NodeFailed as failure:
            self._state["status"] = "failed"
            self._state["error"] = str(failure)
            self._emit("run.finished", status="failed", error=str(failure), usage=self._state.get("usage"))
            await self._checkpoint(final=True)
            raise ApplicationError(str(failure), type="NodeFailed", non_retryable=True) from None
        self._emit("run.finished", status="success", usage=self._state.get("usage"))
        await self._checkpoint(final=True)
        return {
            "status": "success",
            "output": self._state["output"],
            "nodes": node_outputs_for_context(self._state),
            "usage": self._state.get("usage"),
        }

    async def execute_superstep(self, ir: dict[str, Any], layer: list[str], run_input: Any, meta: dict[str, Any]) -> None:
        """Run every node of one layer; independent nodes execute concurrently."""
        for start in range(0, len(layer), MAX_PARALLEL):
            batch = layer[start:start + MAX_PARALLEL]
            await asyncio.gather(*(self._run_node(ir, node_id, run_input, meta) for node_id in batch))

    async def _run_node(self, ir: dict[str, Any], node_id: str, run_input: Any, meta: dict[str, Any]) -> None:
        nodes_state = self._state.setdefault("nodes", {})
        if nodes_state.get(node_id, {}).get("status") in ("success", "skipped"):
            return  # already done in a previous attempt
        node = ir["nodes"][node_id]
        only = meta.get("only")  # "Execute step": just this block and the blocks that lead to it
        if isinstance(only, list) and node_id not in only:
            nodes_state[node_id] = {"status": "skipped", "outputs": {}}
            self._emit("node.skipped", node_id, label=node.get("label"), reason="not part of this step")
            return
        resolved = resolve_inputs_for_node(ir, node_id, self._state, run_input)
        if not resolved["active"]:
            nodes_state[node_id] = {"status": "skipped", "outputs": {}}
            self._emit("node.skipped", node_id, label=node.get("label"))
            return
        first_output = (node.get("outputs") or ["main"])[0]
        if node.get("disabled"):  # Deactivate: the block is passed over; its input goes on unchanged
            nodes_state[node_id] = {"status": "success", "disabled": True,
                                    "outputs": {first_output: resolved["input"]}}
            self._emit("node.skipped", node_id, label=node.get("label"), reason="turned off")
            return
        if "pinned" in node and meta.get("use_pins"):  # Pin: editor test runs reuse the saved result
            now = workflow.now().isoformat()
            nodes_state[node_id] = {"status": "success", "pinned": True, "started_at": now, "finished_at": now,
                                    "outputs": {first_output: node["pinned"]}}
            self._emit("node.finished", node_id, status="success", pinned=True, duration_ms=0)
            return
        started = workflow.now()
        info: dict[str, Any] = {"status": "running", "started_at": started.isoformat()}
        nodes_state[node_id] = info
        self._emit("node.started", node_id, node_type=node["type"], label=node.get("label"))
        try:
            if node["type"] == "wait":
                info["outputs"] = await self._wait(node, resolved["input"])
            elif node["type"] == "approval":
                info["outputs"] = await self.pause_for_approval(node, resolved["input"])
            elif node["type"] == "agent":
                info["outputs"] = await self.run_agent(ir, node, resolved, run_input, meta, info)
            elif node["type"] == "route_agent":
                info["outputs"] = await self.run_router(ir, node, resolved, run_input, meta, info)
            else:
                info.update(await self._execute_activity(ir, node, resolved, run_input, meta))
                self._add_usage(info.get("usage"))
            info["status"] = "success"
        except (ActivityError, ApplicationError) as error:
            info["error"] = _error_message(error)
            if node["config"].get("continue_on_fail"):
                info["status"] = "success"
                info["outputs"] = {node["outputs"][0]: {"error": info["error"]}}
            else:
                info["status"] = "failed"
                raise _NodeFailed(f"Node '{node.get('label') or node_id}' failed: {info['error']}") from None
        finally:
            finished = workflow.now()
            info["finished_at"] = finished.isoformat()
            self._emit("node.finished", node_id, status=info["status"], error=info.get("error"),
                       duration_ms=round((finished - started).total_seconds() * 1000), usage=info.get("usage"))

    # ----- agent node --------------------------------------------------------
    async def run_agent(self, ir, node, resolved, run_input, meta, info) -> dict[str, Any]:
        """Agent node in the graph: runs the shared AgentLoop at depth 1."""
        labels = {i: n.get("label") for i, n in ir["nodes"].items() if n.get("label")}
        loop = AgentLoop(
            node["config"],
            depth=1,
            current_input=resolved["input"],
            run_input=run_input,
            node_outputs=node_outputs_for_context(self._state),
            labels=labels,
            meta=meta,
            id_prefix=f"{self._workflow_id}/{node['id']}",
            memory_scope=node["id"],
            on_usage=self._add_usage,
            on_step=self._checkpoint,  # progress is visible in the run while the agent works
            on_event=self._emit,
            on_flush=self._outbox.flush,  # live view: deliver events right after each LLM call
            run_workflow_id=self._workflow_id,
        )
        info["agent"] = {"steps": loop.trace, "usage": loop.usage}
        return {"main": await loop.run()}

    # ----- route to agent (front desk) ---------------------------------------
    async def run_router(self, ir, node, resolved, run_input, meta, info) -> dict[str, Any]:
        """The AI picks one agent from the registry list the API built; the API re-checks the pick and prepares the
        chosen agent's run (every normal run check); it then runs as a child of this run and its answer comes back."""
        config = node["config"]
        context = build_expression_context(
            run_input=run_input, node_outputs=node_outputs_for_context(self._state),
            labels={i: n.get("label") for i, n in ir["nodes"].items() if n.get("label")},
            current_input=resolved["input"], run_meta=meta, now=workflow.now().isoformat())
        text = str(render_parameter(config.get("text") or "", context)).strip()
        tags = render_parameter(config.get("tags"), context) if config.get("tags") else []
        tags = [str(t).strip() for t in tags if str(t).strip()] if isinstance(tags, list) else []
        if not text:
            raise ApplicationError("The request to route is empty.", non_retryable=True)
        verdict = await workflow.execute_activity(
            route_pick,
            {"workflow_id": self._workflow_id, "text": text,
             "config": {**{k: config.get(k) for k in ("model", "base_url", "credential_id", "min_confidence",
                                                       "instructions")}, "tags": tags}},
            start_to_close_timeout=timedelta(seconds=120),
            retry_policy=RetryPolicy(maximum_attempts=3, initial_interval=timedelta(seconds=2)))
        usage = verdict.pop("usage", None) or {}
        self._add_usage(usage)
        info["usage"] = usage
        self._emit("router.decision", node["id"], routed=verdict["routed"], agent=verdict.get("agent"),
                   confidence=verdict.get("confidence"), reason=verdict.get("reason"),
                   candidates=verdict.get("candidates"))
        if not verdict["routed"]:
            message = str(config.get("refusal_message") or "").strip() or ROUTER_REFUSAL
            result = {"routed": False, "text": message, "reason": verdict.get("reason"),
                      "candidates": verdict.get("candidates")}
            if config.get("create_task_when_unsure"):
                task_node = {"id": f"{node['id']}/needs-a-person", "type": "create_task",
                             "label": f"{node.get('label') or 'Front desk'}: needs a person", "outputs": ["main"],
                             "config": {"title": f"Request no agent could take: {text[:80]}",
                                        "details": f"Request: {text[:1500]}\nWhy not routed: {verdict.get('reason')}",
                                        "priority": "normal", "due_in_days": 1,
                                        "dedupe_key": f"router:{self._workflow_id}:{node['id']}"}}
                task = await self._execute_activity(ir, task_node, resolved, run_input, meta)
                result["task"] = (task.get("outputs") or {}).get("main")
            return {"main": result}
        depth = int(meta.get("router_depth") or 0) + 1
        prepared = await workflow.execute_activity(
            router_prepare,
            {"workflow_id": self._workflow_id,
             "body": {"graph_id": verdict["agent"]["id"], "depth": depth, "tags": tags,
                      "confidence": verdict.get("confidence"), "reason": verdict.get("reason"),
                      "input": {**(run_input if isinstance(run_input, dict) else {}), "question": text}}},
            start_to_close_timeout=timedelta(seconds=60), retry_policy=RetryPolicy(maximum_attempts=1))
        self._emit("router.started", node["id"], agent=verdict["agent"], run_id=prepared["run_id"])
        await self._outbox.flush()
        try:
            child = await workflow.execute_child_workflow(
                RunGraphWorkflow.execute_graph_workflow, prepared["payload"], id=prepared["workflow_id"])
        except ChildWorkflowError as error:
            raise ApplicationError(f"The agent '{verdict['agent']['name']}' (run {prepared['run_id']}) failed: "
                                   f"{_error_message(error)}", non_retryable=True) from None
        output = child.get("output")
        answer = output.get("text") if isinstance(output, dict) and isinstance(output.get("text"), str) else output
        return {"main": {"routed": True, "agent": verdict["agent"], "confidence": verdict.get("confidence"),
                         "reason": verdict.get("reason"), "run_id": prepared["run_id"], "text": answer,
                         "result": output, "agent_usage": child.get("usage")}}

    def _add_usage(self, usage: dict[str, int] | None) -> None:
        """Run-level token totals across every LLM call (shown in the run status)."""
        if not usage:
            return
        totals = self._state.setdefault("usage", {"input_tokens": 0, "output_tokens": 0, "llm_calls": 0})
        for key in totals:
            totals[key] += int(usage.get(key, 0))

    async def _execute_activity(self, ir, node, resolved, run_input, meta) -> dict[str, Any]:
        # AI providers rate-limit often (Groq's free plan: 8,000 tokens a minute, "try again in 9.8s"), so every block
        # that calls an AI model (LLM, Draft messages, Classify, Summarise ...) retries 3 times, 5 s / 10 s / 20 s apart.
        # Before 24 Nov only the LLM block retried, so a Draft messages step right after a busy agent failed.
        calls_ai = node["type"] == "llm" or bool(node["config"].get("model"))
        retries = int(node["config"].get("retries", 3 if calls_ai else 0) or 0)
        request = {
            "node": node,
            "input": resolved["input"],
            "inputs": resolved["inputs"],
            "run_input": run_input,
            "node_outputs": node_outputs_for_context(self._state),
            "labels": {i: n.get("label") for i, n in ir["nodes"].items() if n.get("label")},
            "order": ir["order"],
            "run": meta,
            "variables": meta.get("variables", {}),
        }
        return await workflow.execute_activity(
            execute_node,
            request,
            start_to_close_timeout=timedelta(seconds=float(node["config"].get("timeout_seconds", NODE_TIMEOUT.seconds))),
            retry_policy=RetryPolicy(
                maximum_attempts=retries + 1,
                initial_interval=timedelta(seconds=5 if calls_ai else 1),
                backoff_coefficient=2.0,
            ),
        )

    async def _wait(self, node: dict[str, Any], value: Any) -> dict[str, Any]:
        await asyncio.sleep(float(node["config"].get("seconds", 0)))  # durable Temporal timer
        return {"main": value}

    async def pause_for_approval(self, node: dict[str, Any], value: Any) -> dict[str, Any]:
        """Mark the run as paused and wait for an 'approval' signal for this node."""
        node_id = node["id"]
        self._state["status"] = "paused"
        self._state["nodes"][node_id]["status"] = "waiting"
        self._state["waiting_for"] = {"node_id": node_id, "message": node["config"].get("message", "")}
        self._emit("run.paused", node_id, message=node["config"].get("message", ""))
        await self._checkpoint(force=True)  # the UI must see 'paused' right away
        timeout = node["config"].get("timeout_seconds")
        try:
            await workflow.wait_condition(
                lambda: node_id in self._approvals,
                timeout=timedelta(seconds=float(timeout)) if timeout else None,
            )
            decision = self._approvals[node_id]
        except asyncio.TimeoutError:
            decision = {"approved": False, "comment": "Approval timed out."}
        self._state["status"] = "running"
        self._state.pop("waiting_for", None)
        self._emit("run.resumed", node_id, approved=bool(decision.get("approved")), comment=decision.get("comment"))
        payload = {"input": value, "decision": decision}
        return {"approved": payload} if decision.get("approved") else {"rejected": payload}

    async def _checkpoint(self, *, force: bool = False, final: bool = False) -> None:
        """Persist run state to the API.

        Progress saves are throttled (at most one per CHECKPOINT_INTERVAL) and
        give up fast; pause and final saves always happen, and the final one
        retries with backoff until the API accepts it, so the runs table never
        stays 'running' for a finished run. ``seq`` lets the API drop stale saves.
        """
        now = workflow.now()
        if not (force or final) and self._last_checkpoint and now - self._last_checkpoint < CHECKPOINT_INTERVAL:
            return
        self._last_checkpoint = now
        self._state["seq"] = self._state.get("seq", 0) + 1
        self._state["event_seq"] = self._outbox.seq
        sending = list(self._outbox.pending)
        policy = (
            RetryPolicy(maximum_attempts=20, initial_interval=timedelta(seconds=1),
                        backoff_coefficient=2.0, maximum_interval=timedelta(seconds=30))
            if final else RetryPolicy(maximum_attempts=2, initial_interval=timedelta(milliseconds=500))
        )
        try:
            await workflow.execute_activity(
                checkpoint_state,
                args=[self._workflow_id, {**self._state, "events": sending}],
                start_to_close_timeout=CHECKPOINT_TIMEOUT,
                retry_policy=policy,
            )
            self._outbox.mark_delivered(sending)
        except ActivityError as error:  # events stay queued for the next checkpoint
            workflow.logger.warning("Checkpoint failed: %s", _error_message(error))


def _input_for_plain_task(prompt: Any, current_input: Any, depth: int) -> str:
    """A task written in plain words (no {{ }} blanks) still sees what the run was given - e.g. the names typed in
    the Run window - so nobody has to learn blanks for the common case. Sub-agents get their arguments already."""
    if depth != 1 or "{{" in str(prompt or ""):
        return ""
    if isinstance(current_input, dict):
        data = {k: v for k, v in current_input.items() if v not in (None, "", [], {})}
        if not data:
            return ""
        text = str(next(iter(data.values()))) if len(data) == 1 and isinstance(next(iter(data.values())), str) \
            else json.dumps(data, ensure_ascii=False, indent=1, default=str)
    elif isinstance(current_input, str) and current_input.strip():
        text = current_input
    else:
        return ""
    return f"\n\nInput:\n{text[:6000]}"


class AgentLoop:
    """The LLM <-> tools loop, shared by the agent node and by sub-agents.

    Every LLM call and tool call is its own activity, so the loop is durable:
    after a crash Temporal replays it without calling the model again. A tool
    whose node type is ``agent`` runs as a child ``AgentWorkflow`` one level
    deeper - that is how a supervisor agent delegates to worker agents.
    """

    def __init__(self, config, *, depth, current_input, run_input, node_outputs, labels, meta,
                 id_prefix, memory_scope="agent", on_usage=None, on_step=None, on_event=None, on_flush=None,
                 run_workflow_id=""):
        self.config = config
        self.on_event = on_event
        self.on_flush = on_flush
        self._safety_seen: dict[str, tuple[bool, list[str], float | None]] = {}   # input checks, once per text
        self.run_workflow_id = run_workflow_id  # the RunGraphWorkflow whose event log everything goes to
        self.memory_scope = memory_scope  # stable path like "boss/researcher" (not the per-run workflow id)
        self.memory_note: str | None = None
        self.memory_session = ""
        self.memory_trimmed = 0
        self.memory_summarized = 0
        self.depth = depth
        self.records_read: set[str] = set()   # [type:key] of every Business-objects record read (citation check)
        self.run_input = run_input
        self.current_input = current_input
        self.node_outputs = node_outputs
        self.labels = labels
        self.meta = meta
        self.id_prefix = id_prefix
        self.on_usage = on_usage
        self.on_step = on_step
        self.usage = {"input_tokens": 0, "output_tokens": 0, "llm_calls": 0}
        self.trace: list[dict[str, Any]] = []
        self.pinned_tool_calls: set[str] = set()  # data-dictionary results: never shortened
        self.context = build_expression_context(
            run_input=run_input, node_outputs=node_outputs, labels=labels, current_input=current_input,
            run_meta=meta, now=workflow.now().isoformat(),
            tool_args=current_input if isinstance(current_input, dict) else None,
        )

    def _event(self, type_: str, **data: Any) -> None:
        if self.on_event:
            self.on_event(type_, self.memory_scope, **data)

    def _charge(self, usage: dict[str, int] | None) -> None:
        if not usage:
            return
        for key in self.usage:
            self.usage[key] += int(usage.get(key, 0))
        if self.on_usage:
            self.on_usage(usage)

    # ----- memory (cluster 12) ------------------------------------------------
    def _memory_settings(self) -> dict[str, Any]:
        return self.config.get("memory") or {}

    def _memory_key(self) -> str | None:
        """Opaque key for this agent's conversation, or None when memory is off.

        Scoped by graph + agent path + session (agentforge_core.memory.memory_key),
        so different graphs/agents never share a conversation.
        """
        memory = self._memory_settings()
        if memory.get("type", "none") == "none":
            return None
        try:
            session = render_parameter(memory.get("session_id") or "{{ $trigger.session_id }}", self.context)
        except ExpressionError:
            session = None
        if session in (None, ""):
            self.memory_note = "memory skipped: no session_id for this run"
            return None
        self.memory_session = str(session)
        return memory_key(self.meta.get("graph_id"), self.memory_scope, self.memory_session)

    def _memory_meta(self) -> dict[str, Any]:
        return {"graph_id": self.meta.get("graph_id"), "scope": self.memory_scope, "session_id": self.memory_session}

    async def _load_history(self, key: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """History to put in front of the prompt + the raw load (for summarising later)."""
        memory = self._memory_settings()
        kind = memory["type"]
        limit = int(memory.get("window", DEFAULT_MEMORY_WINDOW)) if kind == "window" else MAX_MEMORY_BUFFER
        try:
            loaded = await workflow.execute_activity(
                load_memory, args=[key, limit], start_to_close_timeout=timedelta(seconds=10),
                retry_policy=RetryPolicy(maximum_attempts=3),
            )
        except ActivityError as error:  # memory is best-effort: answer without it rather than fail
            self.memory_note = f"memory unavailable: {_error_message(error)}"
            return [], {"summary": None, "messages": []}
        budget = int(memory.get("max_tokens", DEFAULT_MAX_TOKENS))
        raw = [{"role": m["role"], "content": m["content"]} for m in loaded["messages"]]
        history: list[dict[str, Any]] = []
        if kind == "summary" and loaded.get("summary"):
            summary_msg = {"role": "system", "content": "Summary of the earlier conversation:\n" + loaded["summary"]}
            budget -= estimate_tokens(summary_msg["content"])
            history.append(summary_msg)
        trimmed = trim_to_token_budget(raw, max(budget, 1))
        if len(trimmed) < len(raw):
            self.memory_trimmed = len(raw) - len(trimmed)
        return history + trimmed, loaded

    async def _save_exchange(self, key: str, user_text: str, answer: str) -> None:
        if self._memory_settings().get("redact_pii"):
            user_text, answer = redact_pii(user_text), redact_pii(answer)
        try:
            await workflow.execute_activity(
                save_memory,
                args=[key, [{"role": "user", "content": user_text}, {"role": "assistant", "content": answer}],
                      self._memory_meta()],
                start_to_close_timeout=timedelta(seconds=10), retry_policy=RetryPolicy(maximum_attempts=5),
            )
        except ActivityError as error:
            self.memory_note = f"memory not saved: {_error_message(error)}"

    async def _maybe_summarize(self, key: str, loaded: dict[str, Any], user_text: str, answer: str) -> None:
        """'summary' memory: when the verbatim tail outgrows the budget, fold the older part into the summary.

        Only messages that were LOADED (and so have ids) are folded; the newest
        `keep_recent` messages always stay verbatim.
        """
        memory = self._memory_settings()
        budget = int(memory.get("max_tokens", DEFAULT_MAX_TOKENS))
        keep_recent = int(memory.get("keep_recent", DEFAULT_KEEP_RECENT))
        stored = loaded.get("messages") or []
        tail_tokens = sum(estimate_tokens(m["content"]) for m in stored) + estimate_tokens(user_text) + estimate_tokens(answer)
        if tail_tokens <= budget:
            return
        foldable = stored[: max(0, len(stored) + 2 - keep_recent)]  # +2 = this run's exchange (not loaded, no ids)
        if not foldable:
            return
        try:
            reply = await workflow.execute_activity(
                llm_chat,
                {"credential_id": self.config.get("credential_id"), "base_url": self.config.get("base_url"),
                 "model": memory.get("summary_model") or self.config["model"],
                 "messages": summary_request(loaded.get("summary"), foldable), "max_tokens": 400},
                start_to_close_timeout=timedelta(seconds=90), retry_policy=RetryPolicy(maximum_attempts=2),
            )
            self._charge(reply["usage"])
            summary = (reply["message"].get("content") or "").strip()
            if memory.get("redact_pii"):
                summary = redact_pii(summary)
            if summary:
                await workflow.execute_activity(
                    save_summary, args=[key, summary, int(foldable[-1]["id"]), self._memory_meta()],
                    start_to_close_timeout=timedelta(seconds=10), retry_policy=RetryPolicy(maximum_attempts=5),
                )
                self.memory_summarized = len(foldable)
                self._event("memory.summarized", messages=len(foldable), tokens_before=tail_tokens)
        except ActivityError as error:  # a failed summary only means the history stays longer for now
            self.memory_note = f"summary not updated: {_error_message(error)}"

    async def run(self) -> dict[str, Any]:
        config = self.config
        messages: list[dict[str, Any]] = []
        # models don't know the date; "today", "this week", "overdue" need it (workflow.now() is replay-safe).
        # A company's data dictionary may set its own "today" (e.g. test data) - that one wins.
        date_line = (f"Today's date is {workflow.now():%Y-%m-%d} (UTC). If the company's data dictionary has a "
                     "\"today\" field, THAT is today's date instead. Never search tables for today's date.")
        if config.get("system"):
            messages.append({"role": "system", "content": str(render_parameter(config["system"], self.context))})
        skills = [s for s in config.get("_skills") or [] if isinstance(s, dict)]   # copied in when the run started
        for text in skill_instructions(skills):   # "always" skills in full; the "when needed" ones as a list
            messages.append({"role": "system", "content": text})
        if config.get("cite_sources"):   # every fact cites its record; checked by code after the answer
            messages.append({"role": "system", "content": CITE_INSTRUCTION})
        data_tools = {"database", "fhir", "create_task", "update_records"}
        if any(((t.get("node") or {}).get("type") in data_tools) for t in config.get("tools") or [] if isinstance(t, dict)):
            messages.append({"role": "system", "content": date_line})  # agents working on records need the date
        user_text = str(render_parameter(config["prompt"], self.context))
        user_text += _input_for_plain_task(config["prompt"], self.current_input, self.depth)
        if self.meta.get("trigger") in ("chat", "webhook", "mcp"):   # written by someone outside: input check
            user_text = await self._check_input(user_text, "run input")
        memory_key_ = self._memory_key()
        history, loaded = await self._load_history(memory_key_) if memory_key_ else ([], {})
        messages.extend(history)
        messages.append({"role": "user", "content": user_text})
        tools = {t["name"]: t for t in config.get("tools") or []}
        mcp = [t for t in tools.values() if (t.get("node") or {}).get("type") == "mcp"]
        if mcp:   # MCP servers: their READ-ONLY tools become functions (listed in an activity: network)
            listed = await workflow.execute_activity(
                mcp_list_tools, {"workflow_id": self.run_workflow_id or self.meta.get("workflow_id", ""),
                                 "tools": [{"name": t["name"], "config": (t.get("node") or {}).get("config") or {}}
                                           for t in mcp]},
                start_to_close_timeout=timedelta(seconds=60), retry_policy=RetryPolicy(maximum_attempts=2))
            for entry in mcp:
                tools.pop(entry["name"], None)
            for function in listed.get("functions") or []:
                tools[function["name"]] = function
            if listed.get("notes"):
                self._event("mcp.tools", notes=listed["notes"][:20], offered=[f["name"] for f in listed["functions"]])
        tool_defs = [
            {"type": "function", "function": {
                "name": t["name"],
                "description": t.get("description") or _default_tool_description(t),
                "parameters": t.get("parameters") or _default_tool_parameters(t),
            }}
            for t in tools.values()
        ]
        skill_tool = skill_tool_definition(skills)
        if skill_tool and SKILL_TOOL not in tools:   # use_skill: read a "when needed" skill's instructions
            tool_defs.append(skill_tool)
            tools[SKILL_TOOL] = {"name": SKILL_TOOL, "node": {"type": "skill", "config": {}}, "_skills": skills}
        max_steps = int(config.get("max_steps", DEFAULT_AGENT_STEPS))
        token_budget = config.get("max_total_tokens")
        text, stopped = "", "max_steps"

        budget = config.get("context_budget_tokens")
        if not budget and "groq.com" in str(config.get("base_url") or ""):
            # Groq's free plan refuses any single request over 8,000 tokens (HTTP 413) and research agents pass it
            # after a few searches (24 Nov: 10,553). Nobody building in plain words knows this setting exists, so
            # agents on Groq keep each request under the limit by shortening older search results.
            budget = GROQ_DEFAULT_CONTEXT_BUDGET
        for step in range(1, max_steps + 1):
            asked_at = workflow.now()
            request_messages, max_tokens = fit_request(messages, tool_defs, budget, config.get("max_tokens"),
                                                       self.pinned_tool_calls)
            reply = await workflow.execute_activity(
                llm_chat,
                {
                    "credential_id": config.get("credential_id"),
                    "base_url": config.get("base_url"),
                    "model": config["model"],
                    # older tool results are shortened so requests stay under provider size / per-minute limits
                    "messages": request_messages,
                    "tools": tool_defs,
                    "temperature": config.get("temperature"),
                    "max_tokens": max_tokens,
                    "json_output": config.get("json_output") and not tool_defs,
                    "workflow_id": self.run_workflow_id or self.meta.get("workflow_id", ""),
                },
                start_to_close_timeout=timedelta(seconds=90),
                retry_policy=LLM_RETRY,
            )
            self._charge(reply["usage"])
            message = reply["message"]
            messages.append(message)
            text = message.get("content") or ""
            calls = message.get("tool_calls") or []
            self._event(
                "llm.call", step=step, depth=self.depth, model=reply.get("model") or config["model"],
                input_tokens=reply["usage"].get("input_tokens", 0), output_tokens=reply["usage"].get("output_tokens", 0),
                latency_ms=round((workflow.now() - asked_at).total_seconds() * 1000),
                finish_reason=reply.get("finish_reason"),
                tool_calls=[c.get("function", {}).get("name") for c in calls],
                prompt_preview=_preview(messages[-2].get("content") if len(messages) > 1 else ""),
                response_preview=_preview(text),
            )
            if self.on_flush:  # show this step before (possibly slow) tool calls start
                await self.on_flush()
            self.trace.append({"step": step, "tool_calls": [c.get("function", {}).get("name") for c in calls]})
            if not calls:
                # an empty answer cut off by the token limit (reasoning models think inside max_tokens) is not final
                stopped = "final" if text or reply.get("finish_reason") != "length" else "answer_cut_off"
                break
            if token_budget and self.usage["input_tokens"] + self.usage["output_tokens"] >= int(token_budget):
                stopped = "token_budget"
                break
            results = await asyncio.gather(*(self._run_tool(tools, call, step) for call in calls))
            messages.extend(results)
            if self.on_step:
                await self.on_step()

        if stopped in ("max_steps", "answer_cut_off") and not text:
            # out of steps mid-investigation: one last call WITHOUT tools so the user still gets an answer
            messages.append({"role": "user", "content": "You have used all your tool steps. Do not call tools. "
                             "Give your final answer now, using only what you found so far, and say what is unchecked."})
            reply = await workflow.execute_activity(
                llm_chat,
                {"credential_id": config.get("credential_id"), "base_url": config.get("base_url"),
                 "model": config["model"],
                 # the final answer gets real room: shorten older results harder until ~2000 tokens are free
                 "messages": fit_request(messages, [], budget, config.get("max_tokens"), self.pinned_tool_calls, 2000)[0],
                 "tools": [], "temperature": config.get("temperature"),
                 "max_tokens": fit_request(messages, [], budget, config.get("max_tokens"), self.pinned_tool_calls, 2000)[1],
                 "workflow_id": self.run_workflow_id or self.meta.get("workflow_id", "")},
                start_to_close_timeout=timedelta(seconds=90), retry_policy=LLM_RETRY,
            )
            self._charge(reply["usage"])
            text = reply["message"].get("content") or ""
            self._event("llm.call", step=len(self.trace) + 1, depth=self.depth, model=reply.get("model") or config["model"],
                        input_tokens=reply["usage"].get("input_tokens", 0),
                        output_tokens=reply["usage"].get("output_tokens", 0), finish_reason="final_after_max_steps",
                        tool_calls=[], response_preview=_preview(text))
            stopped = "max_steps_final_answer" if stopped == "max_steps" else "final_after_cut_off"

        text, safety_note = await self._check_output(text, "final answer")   # the exit: checked once, here
        output: dict[str, Any] = {"text": text, "stopped_reason": stopped, "steps": len(self.trace), "usage": self.usage}
        if safety_note:
            output["safety"] = safety_note
        if memory_key_ and text:
            await self._save_exchange(memory_key_, user_text, text)
            if self._memory_settings().get("type") == "summary":
                await self._maybe_summarize(memory_key_, loaded, user_text, text)
        if memory_key_ or self.memory_note:
            info = {"loaded_messages": len(history)}
            if self.memory_trimmed:
                info["trimmed_messages"] = self.memory_trimmed  # dropped to fit max_tokens
            if self.memory_summarized:
                info["summarized_messages"] = self.memory_summarized
            if self.memory_note:
                info["note"] = self.memory_note
            output["memory"] = info
        if config.get("json_output") and stopped == "final":
            try:
                output["json"] = json.loads(text)
            except json.JSONDecodeError:
                output["json_error"] = "The agent's final answer was not valid JSON."
        if config.get("cite_sources"):
            output["citations"] = check_citations(text, self.records_read)
            self._event("citations.checked", status=output["citations"]["status"],
                        verified=len(output["citations"]["verified"]), invented=output["citations"]["invented"][:10])
        return output

    async def _run_tool(self, tools, call, step) -> dict[str, Any]:
        """Execute one tool call; errors are reported back to the model instead of failing the run."""
        call_id = call.get("id", "") or f"s{step}"
        name = call.get("function", {}).get("name", "")
        tool = tools.get(name)
        called_at = workflow.now()
        ok, error_text = True, None
        try:
            if tool is None:
                raise ValueError(f"Unknown tool '{name}'.")
            arguments = json.loads(call.get("function", {}).get("arguments") or "{}")
            if not isinstance(arguments, dict):
                raise ValueError("Tool arguments must be a JSON object.")
            node_type = tool["node"]["type"]
            node_config = tool["node"].get("config") or {}
            if node_type == "skill":   # use_skill: the instructions travel with the run - nothing to call
                self.pinned_tool_calls.add(call_id)   # instructions are never shortened to fit the context
                content = read_skill(tool.get("_skills") or [], arguments)
                self._event("skill.used", skill=str(arguments.get("name") or "")[:64], step=step)
                return {"role": "tool", "tool_call_id": call_id, "content": content}
            if node_type in AGENT_WRITE_TOOL_TYPES:  # AI agents only read company data
                raise ValueError(READ_ONLY_MESSAGE)
            if node_type == "database" and node_config.get("action") == "list_tables":
                self.pinned_tool_calls.add(call_id)   # the company's data dictionary stays in full
            if is_connector(node_type):
                # integration tool: re-check the safety rules, then let the AI fill only the free fields
                connector = get_connector(node_type)
                problems = tool_config_errors(connector, node_config, bool(self.config.get("allow_writes")))
                if problems:
                    raise ValueError(" ".join(problems))
                node_config = merge_tool_arguments(connector, node_config, arguments)
            elif node_type == "consent":
                # only checking; what you fixed (channel, purpose, mode) stays
                node_config = {**{k: arguments[k] for k in CONSENT_TOOL_FIELDS if k in arguments},
                               **{k: v for k, v in node_config.items() if v not in (None, "", [])}, "action": "check"}
            elif node_type == "fhir":
                # the server stays as configured; the AI fills only what you left open
                node_config = {**{k: arguments[k] for k in FHIR_TOOL_FIELDS if k in arguments},
                               **{k: v for k, v in node_config.items() if v not in (None, "", {})}}
            elif node_type == "create_task":
                # the AI writes the task; fields you fixed (assignee, priority ...) stay as configured
                node_config = {**{k: arguments[k] for k in TASK_TOOL_FIELDS if k in arguments},
                               **{k: v for k, v in node_config.items() if v not in (None, "")}}
            elif node_type == "knowledge":
                node_config = knowledge_tool_config(node_config, arguments)
            elif node_type == "objects":
                node_config = objects_tool_config(node_config, arguments)
            elif node_type == "mcp":   # the server tool stays as listed; the AI fills only its arguments
                node_config = {**node_config, "arguments": arguments}
            elif node_type == "database":
                # AI agents never write queries: the AI may only pick a table to describe; a query tool runs the
                # fixed SQL a person saved, or is refused
                if is_ai_sql_tool("database", node_config):
                    raise ValueError(NO_AI_SQL_MESSAGE)
                node_config = {**node_config, **{k: arguments[k] for k in ("table",)
                                                 if k in arguments and not node_config.get(k)}}
            direction = tool_direction(node_type, node_config)
            if direction == "out":   # a message about to leave: checked like a final answer, BEFORE it is sent
                _, note = await self._check_output(json.dumps(arguments, default=str), f"tool {name}")
                if note and note["action"] == "block":
                    raise ValueError("Held by the safety check, not sent: " + (note.get("reason") or "it looked unsafe"))
            if node_type == "agent":
                content = await self._run_sub_agent(name, call_id, node_config, arguments)
            else:
                result = await workflow.execute_activity(
                    execute_node,
                    {
                        "node": {"id": f"tool:{name}", "type": node_type, "label": name, "config": node_config},
                        "input": arguments,
                        "tool_args": arguments,
                        "run_input": self.run_input,
                        "node_outputs": self.node_outputs,
                        "run": self.meta,
                    },
                    start_to_close_timeout=NODE_TIMEOUT,
                    retry_policy=RetryPolicy(maximum_attempts=2),
                )
                self._charge(result.get("usage"))
                content = json.dumps(primary_output(result["outputs"]), default=str)
                if node_type == "objects":
                    self.records_read |= records_read(primary_output(result["outputs"]))
            if direction == "in":   # text written outside the company: prompt-injection check before the AI reads it
                content = await self._check_input(content, f"tool {name}")
        except (ActivityError, ChildWorkflowError, ApplicationError, ValueError, json.JSONDecodeError) as error:
            ok, error_text = False, _error_message(error)
            content = json.dumps({"error": error_text})
        self._event("tool.call", tool=name, step=step, ok=ok, error=error_text,
                    kind=(tool or {}).get("node", {}).get("type"),
                    duration_ms=round((workflow.now() - called_at).total_seconds() * 1000),
                    result_preview=_preview(content))
        limit = int(self.config.get("max_tool_result_chars") or MAX_TOOL_RESULT_CHARS)
        if len(content) > limit:
            content = content[:limit] + f" …(cut at {limit} characters - use a narrower query: WHERE, GROUP BY, LIMIT)"
        return {"role": "tool", "tool_call_id": call_id, "content": content}

    # ----- safety layers (agentforge_core/safety.py) -----------------------------------------------------------
    def _model_checks(self) -> bool:
        """The safety models live on Groq: used when this agent's AI key is a Groq key (else: free code checks)."""
        return safety_settings(self.config)["model_checks"] and "groq.com" in str(self.config.get("base_url") or "")

    async def _safety_call(self, model: str, messages: list[dict[str, Any]], max_tokens: int) -> str | None:
        try:
            reply = await workflow.execute_activity(
                llm_chat, {"credential_id": self.config.get("credential_id"), "base_url": self.config.get("base_url"),
                           "model": model, "messages": messages, "tools": [], "max_tokens": max_tokens,
                           "workflow_id": self.run_workflow_id or self.meta.get("workflow_id", "")},
                start_to_close_timeout=timedelta(seconds=60), retry_policy=LLM_RETRY)
        except (ActivityError, ApplicationError) as error:   # the check itself failed: carry on with code checks
            self._event("safety.check_failed", model=model, error=_error_message(error)[:200])
            return None
        self._charge(reply.get("usage"))
        return reply["message"].get("content")

    async def _check_input(self, text: str, source: str) -> str:
        """Input layer: free code check, then Prompt Guard on the pieces. Flag = warn the AI; block = hide the text.
        Block needs the classifier to agree: a phrase match alone only flags, so ordinary text is never hidden."""
        mode = safety_settings(self.config)["input"]
        if mode == "off" or not (text or "").strip():
            return text
        key = safety_fingerprint(text)
        if key not in self._safety_seen:
            signals, score = injection_signals(text), None
            if self._model_checks():
                scores = []
                for piece in safety_chunks(text):
                    value = guard_score(await self._safety_call(PROMPT_GUARD_MODEL, [{"role": "user", "content": piece}], 20))
                    if value is not None:
                        scores.append(value)
                score = max(scores) if scores else None
            self._safety_seen[key] = (bool(signals) or (score is not None and score >= INJECTION_THRESHOLD), signals, score)
        hit, signals, score = self._safety_seen[key]
        if not hit:
            return text
        confirmed = score is not None and score >= INJECTION_THRESHOLD
        action = "block" if mode == "block" and confirmed else "flag"
        self._event("safety.input", source=source, action=action, score=score, signals=signals[:3])
        return BLOCKED_INPUT if action == "block" else safety_mark(text, signals, score)

    async def _check_output(self, text: str, where: str) -> tuple[str, dict[str, Any] | None]:
        """Output layer, only at exits: free check for secrets / personal data, then the safeguard model's policy."""
        mode = safety_settings(self.config)["output"]
        if mode == "off" or not (text or "").strip():
            return text, None
        signals = leak_signals(text)
        verdict = moderator_verdict(await self._safety_call(SAFEGUARD_MODEL, moderator_messages(text), 400)) \
            if self._model_checks() else None
        violation = hard_leak(signals) or bool(verdict and verdict["violation"])
        if not violation and not signals:
            return text, None
        reason = (verdict or {}).get("reason") or ", ".join(signals[:3])
        note = {"where": where, "action": mode if violation else "noted", "signals": signals[:5],
                "category": (verdict or {}).get("category"), "reason": reason}
        self._event("safety.output", **note)
        if violation and mode == "block":
            return SAFETY_HELD.format(reason=reason or "unsafe content"), note
        return text, note

    async def _run_sub_agent(self, name, call_id, config, arguments) -> str:
        """Delegate to another agent as a child workflow, one level deeper."""
        if self.depth >= MAX_AGENT_DEPTH:
            raise ValueError(f"Sub-agent '{name}' not started: maximum agent nesting depth ({MAX_AGENT_DEPTH}) reached.")
        result = await workflow.execute_child_workflow(
            AgentWorkflow.run,
            {
                "config": config,
                "depth": self.depth + 1,
                "input": arguments,
                "run_input": self.run_input,
                "node_outputs": self.node_outputs,
                "labels": self.labels,
                "run": self.meta,
                "memory_scope": f"{self.memory_scope}/{name}",
                "run_workflow_id": self.run_workflow_id,
            },
            id=f"{self.id_prefix}/{name}-{call_id}",
            execution_timeout=timedelta(minutes=15),  # never outlive the step waiting for it
        )
        self._charge(result.get("usage"))
        undelivered = result.get("undelivered_events") or []
        if undelivered and self.run_workflow_id:  # the sub-agent could not deliver them itself: try once more
            try:
                await workflow.execute_activity(
                    emit_events, args=[self.run_workflow_id, result.get("event_source", ""), undelivered],
                    start_to_close_timeout=timedelta(seconds=5), retry_policy=RetryPolicy(maximum_attempts=3))
            except ActivityError as error:
                workflow.logger.warning("Sub-agent events lost: %s", _error_message(error))
        self._event("subagent.finished", tool=name, steps=result.get("steps"),
                    stopped_reason=result.get("stopped_reason"), usage=result.get("usage"))
        self.trace[-1].setdefault("sub_agents", []).append(
            {"tool": name, "steps": result.get("steps"), "stopped_reason": result.get("stopped_reason"),
             "usage": result.get("usage")}
        )
        answer = {"text": result.get("text", "")}
        if "json" in result:
            answer["json"] = result["json"]
        if result.get("stopped_reason") != "final":
            answer["note"] = f"sub-agent stopped early ({result.get('stopped_reason')})"
        return json.dumps(answer, default=str)


# AI provider rate limits (429) and outages: be patient - 5 s, 10 s, 20 s, 40 s, 60 s (free plans need this)
LLM_RETRY = RetryPolicy(maximum_attempts=6, initial_interval=timedelta(seconds=5), backoff_coefficient=2.0,
                        maximum_interval=timedelta(seconds=60))
KEEP_FULL_TOOL_RESULTS = 3      # the most recent tool results are sent in full
OLD_TOOL_RESULT_CHARS = 600     # older ones are shortened to this


def compact_tool_results(messages: list[dict[str, Any]], keep_full: int = KEEP_FULL_TOOL_RESULTS,
                         old_chars: int = OLD_TOOL_RESULT_CHARS, pinned: set[str] | None = None) -> list[dict[str, Any]]:
    """A copy of the conversation where all but the last few tool results are shortened.

    Every agent step resends the whole conversation; without this, a data-heavy task (finance queries) grows
    past the provider's request size / tokens-per-minute limit and every further step is refused.
    `pinned` tool results (the company's data dictionary) are never shortened: without them the agent forgets where
    things are and wastes steps listing the tables again.
    """
    pinned = pinned or set()
    tool_positions = [i for i, m in enumerate(messages) if m.get("role") == "tool" and m.get("tool_call_id") not in pinned]
    shorten = set(tool_positions[:-keep_full] if keep_full else tool_positions)
    compacted = []
    for index, message in enumerate(messages):
        content = message.get("content")
        if index in shorten and isinstance(content, str) and len(content) > old_chars:
            message = {**message, "content": content[:old_chars] + " …(older result shortened; query again if needed)"}
        compacted.append(message)
    return compacted


def _request_tokens(messages: list[dict[str, Any]], tool_defs: list[dict[str, Any]]) -> int:
    """Conservative size estimate (SQL/JSON packs ~3 characters per token)."""
    return int(len(json.dumps(messages, default=str)) / 3.2 + len(json.dumps(tool_defs)) / 3.2) + 50


def fit_request(messages: list[dict[str, Any]], tool_defs: list[dict[str, Any]], budget: int | None,
                wanted_max_tokens: int | None, pinned: set[str] | None = None,
                min_room: int = 800) -> tuple[list[dict[str, Any]], int | None]:
    """Make one AI request fit the provider plan's per-request limit (context_budget_tokens on the agent).

    Providers such as Groq's free plan count input + the reserved answer (max_tokens) and reject anything over the
    limit (HTTP 413). We shorten older tool results step by step, then reserve only the space that is left.
    """
    if not budget:
        return compact_tool_results(messages, pinned=pinned), wanted_max_tokens
    request, room = messages, 0
    for keep_full, old_chars in ((KEEP_FULL_TOOL_RESULTS, OLD_TOOL_RESULT_CHARS), (2, 300), (1, 200), (0, 120)):
        request = compact_tool_results(messages, keep_full, old_chars, pinned)
        room = budget - _request_tokens(request, tool_defs) - 300  # safety margin
        if room >= min_room:
            break
    return request, max(256, min(wanted_max_tokens or room, room))


def _preview(value: Any, limit: int = 500) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= limit else text[:limit] + "..."


DATABASE_TOOL_HELP = {
    "list_tables": ("Company database: list the tables and their columns. Call this first so you know the exact "
                    "table and column names.", {}),
    "describe_table": ("Company database: the columns of one table.",
                       {"table": {"type": "string", "description": "Table name from list_tables."}}),
    "query": ("Company database: run ONE read-only SQL SELECT and get the rows back. Use exact table/column names "
              "from list_tables, add LIMIT, and never try to change data (it is refused).",
              {"sql": {"type": "string", "description": "A single SELECT statement."}}),
}


TASK_TOOL_FIELDS = {
    "title": {"type": "string", "description": "What should be done, short (e.g. 'Chase overdue invoice INV-1042')."},
    "details": {"type": "string", "description": "Facts the person needs, with record ids."},
    "priority": {"type": "string", "enum": ["urgent", "high", "normal", "low"]},
    "assignee": {"type": "string", "description": "Person or role responsible (e.g. the account owner)."},
    "due_in_days": {"type": "number", "description": "Days until it is due (0 = today)."},
    "dedupe_key": {"type": "string", "description": "Stable id of the problem, e.g. 'invoice:1042', so the same "
                                                    "open task is not added twice."},
}


FHIR_TOOL_FIELDS = {
    "action": {"type": "string", "enum": ["search", "read", "patient_everything"],
               "description": "search = find records by filters; read = one record by id; patient_everything = all "
                              "records of one patient (id = the patient's id)."},
    "resource_type": {"type": "string", "description": "FHIR type: Patient, Observation, Condition, "
                                                       "MedicationRequest, Encounter, Appointment, ServiceRequest ..."},
    "id": {"type": "string", "description": "Record id (read) or patient id (patient_everything)."},
    "params": {"type": "object", "description": 'FHIR search filters, e.g. {"patient": "123", "category": '
                                                '"laboratory", "date": "ge2026-11-01", "_sort": "-date"}'},
}


CONSENT_TOOL_FIELDS = {
    "contacts": {"type": "array", "items": {"type": "string"}, "description": "Emails or phone numbers to check."},
    "channel": {"type": "string", "enum": ["email", "sms", "whatsapp", "call", "letter"]},
    "purpose": {"type": "string", "enum": ["service", "marketing"]},
}


KNOWLEDGE_TOOL_FIELDS = {"query": {"type": "string", "description": "The question to look up, in plain words."}}


def knowledge_tool_config(config: dict[str, Any], arguments: dict[str, Any]) -> dict[str, Any]:
    """The knowledge base stays as built; the AI writes only the question (unless you fixed one yourself)."""
    merged = dict(config)
    if config.get("query") in (None, "") and "query" in arguments:
        merged["query"] = arguments["query"]
    return merged


OBJECTS_ACTIONS = ["describe", "find", "get", "related"]


def objects_tool_config(config: dict[str, Any], arguments: dict[str, Any]) -> dict[str, Any]:
    """The object types stay as built; the AI writes only the request."""
    request = {k: arguments[k] for k in ("action", "type", "filters", "key", "link", "order", "limit", "page")
               if k in arguments}
    return {"types": list(config.get("types") or []), "request": request}


def _default_tool_description(tool: dict[str, Any]) -> str:
    node = tool.get("node") or {}
    if node.get("type") == "objects":
        types = ", ".join((node.get("config") or {}).get("types") or [])
        return (f"Look up business objects ({types}) by name - read-only. Start with action 'describe' to see a "
                "type's properties and links; then 'find' with filters [{property, op, value}] (op: =, !=, <, <=, >, "
                ">=, contains, in, is_null), 'get' one by its key, or 'related' to follow a link. If describe says "
                "graph is true: 'search' with text finds records by meaning ({type, text, filters?}), and "
                "'connections' follows up to 3 links from one record ({type, key, path: [{link, filters?}]}). A masked "
                "property can only be matched as a whole value (=). 'count' gives how many per value of a property, or per "
                "day, week or month of a date ({type, group_by, bucket?, last?, filters?}); counts under 5 come back "
                "as \"<5\". Masked values stay masked; never guess them. 'truncated': true means more records match: "
                "prefer 'count' or narrower filters; if you really need the rest, ask again with page = the answer's "
                "next_page (same filters and order).")
    if node.get("type") == "knowledge":
        return ("Look up the team's reviewed policies, procedures and documents. Answers come with numbered "
                "sources: cite them as [1], [2] and say so when nothing relevant is found.")
    if node.get("type") == "consent":
        return ("Check which people may be contacted on a channel (opt-outs, and consent for marketing). Check "
                "EVERY person before drafting a message; never contact anyone it blocks.")
    if node.get("type") == "fhir":
        return ("Read health records from the EHR (FHIR R4, read-only). Results are flat rows; some fields may be "
                "masked. Narrow searches with filters (patient, date, category) instead of reading everything.")
    if node.get("type") == "create_task":
        return ("Add ONE follow-up task to the team's Tasks inbox for a person or role. Use it for each item that "
                "needs a human to act; always give a dedupe_key.")
    if node.get("type") == "database":
        config = node.get("config") or {}
        if (config.get("action") or "query") == "query" and str(config.get("sql") or "").strip():
            return ("Company database: runs a fixed, read-only query a person saved for you and returns its rows. "
                    "You cannot change the query.")
        return DATABASE_TOOL_HELP.get(config.get("action", ""), ("Company database", {}))[0]
    if is_connector(str(node.get("type", ""))):
        try:
            return tool_description(get_connector(node["type"]), node.get("config") or {})
        except ValueError:
            pass
    return tool.get("name", "tool")


def _default_tool_parameters(tool: dict[str, Any]) -> dict[str, Any]:
    node = tool.get("node") or {}
    if node.get("type") == "consent":
        fixed = node.get("config") or {}
        props = {k: v for k, v in CONSENT_TOOL_FIELDS.items() if fixed.get(k) in (None, "", [])}
        return {"type": "object", "properties": props, "required": [k for k in ("contacts",) if k in props]}
    if node.get("type") == "fhir":
        fixed = node.get("config") or {}
        props = {k: v for k, v in FHIR_TOOL_FIELDS.items() if fixed.get(k) in (None, "", {})}
        return {"type": "object", "properties": props, "required": [k for k in ("action",) if k in props]}
    if node.get("type") == "create_task":
        fixed = node.get("config") or {}
        props = {k: v for k, v in TASK_TOOL_FIELDS.items() if fixed.get(k) in (None, "")}
        return {"type": "object", "properties": props, "required": [k for k in ("title",) if k in props]}
    if node.get("type") == "objects":
        types = list((node.get("config") or {}).get("types") or [])
        return {"type": "object", "required": ["action", "type"], "properties": {
            "action": {"type": "string", "enum": OBJECTS_ACTIONS},
            "type": {"type": "string", "enum": types},
            "filters": {"type": "array", "items": {"type": "object", "properties": {
                "property": {"type": "string"}, "op": {"type": "string"}, "value": {}}}},
            "key": {"description": "The key of one object (get, related)."},
            "link": {"type": "string", "description": "A link name from 'describe' (related)."},
            "order": {"type": "string", "description": "A property; '-' in front for largest/newest first."},
            "limit": {"type": "integer", "minimum": 1, "maximum": 200},
            "page": {"type": "string", "description": "The next_page value of the previous answer (find / related), "
                                                      "to get the next records. Keep the same filters and order."}}}
    if node.get("type") == "knowledge":
        fixed = node.get("config") or {}
        props = {k: v for k, v in KNOWLEDGE_TOOL_FIELDS.items() if fixed.get(k) in (None, "")}
        return {"type": "object", "properties": props, "required": list(props)}
    if node.get("type") == "database":
        config = node.get("config") or {}
        props = {k: v for k, v in DATABASE_TOOL_HELP.get(config.get("action", ""), ("", {}))[1].items()
                 if not config.get(k)}
        return {"type": "object", "properties": props, "required": list(props)}
    if is_connector(str(node.get("type", ""))):
        try:  # the action's fields you did not fix yourself
            return tool_parameters(get_connector(node["type"]), node.get("config") or {})
        except ValueError:
            return {"type": "object", "properties": {}}
    if tool.get("node", {}).get("type") == "agent":
        # sub-agents receive a task description by default (use {{ $args.task }} in their prompt)
        return {"type": "object", "required": ["task"],
                "properties": {"task": {"type": "string", "description": "What the sub-agent should do."}}}
    return {"type": "object", "properties": {}}


@workflow.defn(name="AgentWorkflow")
class AgentWorkflow:
    """A sub-agent, run as a child workflow of the agent that delegated to it."""

    def __init__(self) -> None:
        self._loop: AgentLoop | None = None
        self._outbox: EventOutbox | None = None

    @workflow.query(name="trace")
    def get_trace(self) -> dict[str, Any]:
        return {"steps": self._loop.trace, "usage": self._loop.usage} if self._loop else {}

    @workflow.run
    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        run_workflow_id = payload.get("run_workflow_id") or ""
        self._outbox = EventOutbox(run_workflow_id, source=workflow.info().workflow_id)
        self._loop = AgentLoop(
            payload["config"],
            depth=int(payload["depth"]),
            current_input=payload.get("input"),
            run_input=payload.get("run_input"),
            node_outputs=payload.get("node_outputs") or {},
            labels=payload.get("labels") or {},
            meta=payload.get("run") or {},
            id_prefix=workflow.info().workflow_id,
            memory_scope=payload.get("memory_scope", "sub-agent"),
            on_event=self._outbox.add,
            on_flush=self._outbox.flush if run_workflow_id else None,
            run_workflow_id=run_workflow_id,
        )
        output = await self._loop.run()
        output["trace"] = self._loop.trace
        if run_workflow_id:
            await self._outbox.flush(force=True)
        if self._outbox.pending:  # could not deliver: hand them to the parent as a fallback
            output["undelivered_events"] = self._outbox.pending
            output["event_source"] = self._outbox.source
        return output


class _NodeFailed(Exception):
    pass


@workflow.defn(name="ScheduleFireWorkflow")
class ScheduleFireWorkflow:
    """Started by a Temporal Schedule; asks the API to start a run of the graph."""

    @workflow.run
    async def run(self, trigger_id: int) -> dict[str, Any]:
        return await workflow.execute_activity(
            fire_schedule_trigger,
            trigger_id,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=3),
        )
