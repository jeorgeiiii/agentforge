"""Execute step: which blocks a run "up to this block" includes."""
import pytest

from agentforge_core.compiler import compile_graph

from app.services.common import ServiceError
from app.services.runs import step_nodes

GRAPH = {
    "nodes": [{"id": "start", "type": "start"}, {"id": "check", "type": "if", "config": {"condition": "{{ $json.ok }}"}},
              {"id": "yes", "type": "set", "config": {"fields": {"a": 1}}},
              {"id": "no", "type": "set", "config": {"fields": {"a": 2}}},
              {"id": "join", "type": "merge", "config": {"mode": "first"}}, {"id": "end", "type": "end"}],
    "edges": [{"source": "start", "target": "check"}, {"source": "check", "target": "yes", "sourceHandle": "true"},
              {"source": "check", "target": "no", "sourceHandle": "false"}, {"source": "yes", "target": "join"},
              {"source": "no", "target": "join"}, {"source": "join", "target": "end"}],
}


def test_step_includes_the_block_and_everything_before_it_in_run_order():
    ir = compile_graph(GRAPH)
    assert step_nodes(ir, "yes") == ["start", "check", "yes"]
    assert step_nodes(ir, "join") == ["start", "check", "yes", "no", "join"] or \
        set(step_nodes(ir, "join")) == {"start", "check", "yes", "no", "join"}
    assert step_nodes(ir, "start") == ["start"]


def test_unknown_block_is_refused():
    with pytest.raises(ServiceError, match="no block"):
        step_nodes(compile_graph(GRAPH), "nope")
