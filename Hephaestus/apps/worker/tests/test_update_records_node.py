"""'Update records' block: sends the change to the API (which checks and writes); refusals become clear errors."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio


def _run(config, previous=None):
    return execute_node({"node": {"id": "mark-paid", "type": "update_records", "config": {
        "data_source_id": 4, "action": "preview", "operation": "update", "table": "orders", **config}},
        "input": previous, "run_input": {}, "run": {"workflow_id": "wf-u"}})


async def test_rows_from_the_previous_block_and_block_id_for_retries(monkeypatch):
    sent = []

    async def fake_api(method, path, json=None, timeout=10):
        sent.append((path, json))
        return {"changes": [], "text": "0 record(s) to update"}

    monkeypatch.setattr(activities.api_client, "call", fake_api)
    await _run({}, {"rows": [{"id": 1, "status": "paid"}]})
    path, body = sent[0]
    assert path == "/internal/data-sources/4/write?workflow_id=wf-u"
    assert body["rows"] == [{"id": 1, "status": "paid"}] and body["block_id"] == "mark-paid"


async def test_refusals_are_clear_errors_not_retries(monkeypatch):
    async def refuse(method, path, json=None, timeout=10):
        raise activities.api_client.InternalApiError('{"detail": "Nothing was changed: changes to orders need a '
                                                     'person\'s approval first"}', status_code=422)

    monkeypatch.setattr(activities.api_client, "call", refuse)
    with pytest.raises(Exception, match="approval"):
        await _run({"action": "apply", "rows": [{"id": 1, "status": "paid"}]})
