"""#11 Schedule & book inside a workflow (no AI)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio


async def test_free_slots_from_the_previous_blocks_bookings():
    outputs = {"appts": {"rows": [{"who": "Dr Rao", "start": "2026-11-16 09:00", "end": "2026-11-16 17:00"}]}}
    result = await execute_node({"node": {"id": "s", "type": "schedule", "config": {
        "action": "find_slots", "busy_rows": '{{ $node["Appointments"].json.rows }}', "resource_field": "who",
        "resources": ["Dr Rao"], "from": "2026-11-16", "days": 1, "duration_minutes": "{{ $trigger.minutes }}"}},
        "input": None, "run_input": {"minutes": 30}, "node_outputs": outputs, "labels": {"appts": "Appointments"},
        "run": {"workflow_id": "wf-s"}})
    out = result["outputs"]["main"]
    assert [s["start"][11:] for s in out["rows"]] == ["17:00", "17:30"]
    assert out["text"].startswith("2 free 30-minute slots, first 2026-11-16 17:00 (Dr Rao)")
