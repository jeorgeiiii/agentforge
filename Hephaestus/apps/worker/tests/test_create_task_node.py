"""'Create task' block: one task per row, texts filled from the row, fixed fields win over the agent's."""
import pytest

from activities import fill_fields, task_specs
from workflow import _default_tool_parameters

from agentforge_core.builtin_nodes import register_builtin_nodes, validate_agent_config


def test_one_task_per_row_with_the_rows_values():
    rows = [{"id": 91, "test_name": "Potassium", "patient_id": "P-3", "clinician": "Dr Rao", "flag": "urgent"},
            {"id": 92, "test_name": "Hb", "patient_id": "P-8", "clinician": "Dr Iyer", "flag": None}]
    specs = task_specs({"title": "Review {test_name} for {patient_id}", "assignee": "{clinician}",
                        "dedupe_key": "lab_result:{id}", "priority": "high", "priority_field": "flag",
                        "due_in_days": 1}, rows)
    assert [s["title"] for s in specs] == ["Review Potassium for P-3", "Review Hb for P-8"]
    assert [s["priority"] for s in specs] == ["urgent", "high"]  # the row's own priority, else the block's
    assert specs[0]["assignee"] == "Dr Rao" and specs[1]["dedupe_key"] == "lab_result:92"
    assert specs[0]["data"]["id"] == 91 and specs[0]["due_in_days"] == 1


def test_single_task_and_unknown_fields_left_visible():
    assert fill_fields("Call {lab} about {order}", {"order": 7}) == "Call {lab} about 7"
    [spec] = task_specs({"title": "Check the fax inbox"}, None)
    assert spec == {"title": "Check the fax inbox", "priority": "normal"}


def test_as_an_agent_tool_the_ai_only_fills_what_you_did_not_fix():
    tool = {"name": "add_task", "node": {"type": "create_task", "config": {"assignee": "Dr Rao", "priority": ""}}}
    params = _default_tool_parameters(tool)
    assert "assignee" not in params["properties"] and "title" in params["required"]
    register_builtin_nodes()
    assert validate_agent_config({"tools": [tool]}) == []
    bad = {"name": "add_task", "node": {"type": "create_task", "config": {"priority": "asap"}}}
    assert validate_agent_config({"tools": [bad]})


def test_nested_row_values_and_a_severity_column_as_priority():
    rows = [{"rule": "K high", "severity": "critical", "record": "obs-30",
             "row": {"test_name": "Potassium", "value": 5.9, "unit": "mmol/L"}},
            {"rule": "Flagged", "severity": "medium", "record": "obs-31", "row": {"test_name": "LDL"}}]
    specs = task_specs({"title": "Review {row.test_name} {row.value} {row.unit}", "dedupe_key": "lab:{record}",
                        "priority_field": "severity"}, rows)
    assert specs[0]["title"] == "Review Potassium 5.9 mmol/L" and specs[0]["dedupe_key"] == "lab:obs-30"
    assert [s["priority"] for s in specs] == ["urgent", "normal"]  # critical -> urgent, medium -> normal
    assert specs[1]["title"] == "Review LDL {row.value} {row.unit}"


@pytest.mark.asyncio
async def test_a_list_that_turns_out_empty_makes_no_task(monkeypatch):
    import pytest  # noqa: F401

    import activities

    calls = []

    async def fake_api(method, path, json=None, timeout=10):
        calls.append(json)
        return {"created": [], "already_open": []}

    monkeypatch.setattr(activities.api_client, "call", fake_api)
    request = {"node": {"id": "t", "type": "create_task", "config": {"title": "Remind {name}", "rows": "{{ $json.rows }}"}},
               "input": {"rows": []}, "run_input": {}, "run": {"workflow_id": "wf-t"}}
    out = (await activities.execute_node(request))["outputs"]["main"]
    assert calls == [] and out["created"] == []
