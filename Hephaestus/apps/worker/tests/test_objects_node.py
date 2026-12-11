"""The Objects block asks the API (run-scoped) for business objects by name; as an agent tool the AI writes the request."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
from activities import execute_node  # noqa: E402


@pytest.mark.asyncio
async def test_objects_block_sends_its_fixed_types(monkeypatch):
    calls = []

    async def fake_call(method, path, json=None, timeout=None):
        calls.append((method, path, json))
        return {"type": "referral", "rows": [{"id": 4, "status": "open"}], "row_count": 1, "truncated": False,
                "source": "Clinic"}

    monkeypatch.setattr(activities.api_client, "call", fake_call)
    request = {"node": {"id": "ob", "type": "objects", "config": {
                   "types": ["patient", "referral"],
                   "request": {"action": "related", "type": "patient", "key": "{{ $input.mrn }}", "link": "referral_patient"}}},
               "input": {"mrn": "P-1"}, "run_input": {"mrn": "P-1"}, "node_outputs": {}, "labels": {},
               "run": {"workflow_id": "wf-9"}}
    out = (await execute_node(request))["outputs"]["main"]
    assert calls[0][1] == "/internal/ontology/objects?workflow_id=wf-9"
    assert calls[0][2] == {"types": ["patient", "referral"],
                           "request": {"action": "related", "type": "patient", "key": "P-1", "link": "referral_patient"}}
    assert out["rows"] == [{"id": 4, "status": "open"}]


@pytest.mark.asyncio
async def test_types_are_read_as_built_never_rendered(monkeypatch):
    async def fake_call(*a, **k):
        raise AssertionError("must not reach the API")

    monkeypatch.setattr(activities.api_client, "call", fake_call)
    request = {"node": {"id": "ob", "type": "objects", "config": {"types": "{{ $input.t }}", "request": {"type": "x"}}},
               "input": {"t": ["patient"]}, "run_input": {}, "node_outputs": {}, "labels": {}, "run": {"workflow_id": "w"}}
    with pytest.raises(Exception, match="object types"):
        await execute_node(request)


def test_as_an_agent_tool_the_ai_writes_the_request():
    from workflow import _default_tool_description, _default_tool_parameters, objects_tool_config
    tool = {"name": "records", "node": {"type": "objects", "config": {"types": ["patient", "referral"]}}}
    params = _default_tool_parameters(tool)
    assert params["properties"]["type"]["enum"] == ["patient", "referral"]
    assert params["properties"]["action"]["enum"] == ["describe", "find", "get", "related"]
    assert "patient" in _default_tool_description(tool) and "describe" in _default_tool_description(tool)
    merged = objects_tool_config({"types": ["patient"]}, {"action": "find", "type": "patient", "types": ["admin"]})
    assert merged == {"types": ["patient"], "request": {"action": "find", "type": "patient"}}
