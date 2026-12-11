"""Runs RunGraphWorkflow end-to-end on Temporal's time-skipping test server."""

import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from temporalio.client import WorkflowFailureError  # noqa: E402
from temporalio.testing import WorkflowEnvironment  # noqa: E402
from temporalio.worker import Worker  # noqa: E402

import agentforge_core  # noqa: E402,F401
from agentforge_core.compiler import compile_graph  # noqa: E402
from activities import checkpoint_state, execute_node  # noqa: E402
from workflow import RunGraphWorkflow  # noqa: E402

pytestmark = pytest.mark.asyncio


def n(id, type, label=None, **config):
    return {"id": id, "type": type, "label": label or id, "config": config}


GRAPH = {
    "nodes": [
        n("start", "start"),
        n("check", "if", condition="{{ $json.total > 100 }}"),
        n("vip", "set", "VIP", fields={"tier": "vip", "who": "{{ $trigger.name }}"}),
        n("normal", "set", "Normal", fields={"tier": "normal"}),
        n("merge", "merge", mode="first"),
        n("greet", "template", template="{{ $json.who }} is {{ $json.tier }}"),
        n("end", "end"),
    ],
    "edges": [
        {"source": "start", "target": "check"},
        {"source": "check", "target": "vip", "sourceHandle": "true"},
        {"source": "check", "target": "normal", "sourceHandle": "false"},
        {"source": "vip", "target": "merge"},
        {"source": "normal", "target": "merge"},
        {"source": "merge", "target": "greet"},
        {"source": "greet", "target": "end"},
    ],
}


async def _run(env, graph, run_input):
    queue = f"test-{uuid.uuid4()}"
    async with Worker(env.client, task_queue=queue, workflows=[RunGraphWorkflow], activities=[execute_node, checkpoint_state]):
        handle = await env.client.start_workflow(
            RunGraphWorkflow.execute_graph_workflow,
            {"ir": compile_graph(graph), "input": run_input, "run": {}},
            id=f"wf-{uuid.uuid4()}",
            task_queue=queue,
        )
        result = await handle.result()
        return await handle.query("state"), result


async def test_branching_graph_runs_end_to_end():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        state, result = await _run(env, GRAPH, {"total": 150, "name": "Ada"})
        assert result["status"] == "success"
        assert result["output"] == "Ada is vip"
        assert state["nodes"]["normal"]["status"] == "skipped"
        assert state["nodes"]["vip"]["status"] == "success"


async def test_failing_node_fails_the_run_with_a_clear_error():
    bad = {
        "nodes": [n("start", "start"), n("t", "template", "Broken", template="{{ $json.missing.key }}"), n("end", "end")],
        "edges": [{"source": "start", "target": "t"}, {"source": "t", "target": "end"}],
    }
    async with await WorkflowEnvironment.start_time_skipping() as env:
        with pytest.raises(WorkflowFailureError) as info:
            await _run(env, bad, {})
        assert "Broken" in str(info.value.cause)


# --- editor block menu: Deactivate, Pin, Execute step -------------------------------------------------------------

LINE = {
    "nodes": [n("start", "start"), n("a", "set", "A", fields={"step": "a"}),
              n("b", "template", "B", template="b saw {{ $json.step }}"), n("end", "end")],
    "edges": [{"source": "start", "target": "a"}, {"source": "a", "target": "b"}, {"source": "b", "target": "end"}],
}


async def _run_with(env, graph, run_input, meta):
    queue = f"test-{uuid.uuid4()}"
    async with Worker(env.client, task_queue=queue, workflows=[RunGraphWorkflow], activities=[execute_node, checkpoint_state]):
        handle = await env.client.start_workflow(
            RunGraphWorkflow.execute_graph_workflow, {"ir": compile_graph(graph), "input": run_input, "run": meta},
            id=f"wf-{uuid.uuid4()}", task_queue=queue)
        result = await handle.result()
        return await handle.query("state"), result


def _with(graph, node_id, **extra):
    return {**graph, "nodes": [{**node, **extra} if node["id"] == node_id else node for node in graph["nodes"]]}


async def test_a_block_that_is_off_passes_its_input_through():
    graph = _with(LINE, "a", disabled=True, config={})   # off: its (empty) settings don't block the run
    async with await WorkflowEnvironment.start_time_skipping() as env:
        state, result = await _run_with(env, graph, {"step": "input"}, {})
    assert state["nodes"]["a"]["disabled"] is True
    assert result["output"] == "b saw input"


async def test_pinned_result_is_used_only_in_editor_test_runs():
    graph = _with(LINE, "a", pinned={"step": "pinned"})
    async with await WorkflowEnvironment.start_time_skipping() as env:
        state, test_run = await _run_with(env, graph, {}, {"use_pins": True})
        _, live_run = await _run_with(env, graph, {}, {})
    assert state["nodes"]["a"]["pinned"] is True and test_run["output"] == "b saw pinned"
    assert live_run["output"] == "b saw a"          # published / trigger runs ignore pins


async def test_execute_step_runs_only_the_block_and_what_leads_to_it():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        state, result = await _run_with(env, LINE, {}, {"only": ["start", "a"]})
    assert state["nodes"]["a"]["status"] == "success"
    assert state["nodes"]["b"]["status"] == "skipped" and state["nodes"]["end"]["status"] == "skipped"
    assert result["output"] == {"step": "a"}
