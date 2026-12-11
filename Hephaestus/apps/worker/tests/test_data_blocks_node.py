"""The data building blocks inside workflows: rows come from the previous block or a named block."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from activities import execute_node  # noqa: E402
from temporalio.exceptions import ApplicationError  # noqa: E402

pytestmark = pytest.mark.asyncio
QUERY_OUTPUT = {"columns": ["id", "amount", "due"], "row_count": 3, "truncated": False, "rows": [
    {"id": 1, "amount": 250000, "due": "2026-09-01"}, {"id": 2, "amount": 900, "due": "2026-11-10"},
    {"id": 2, "amount": 900, "due": "2026-11-10"}]}


def _request(node_type, config, previous=None, outputs=None, labels=None):
    return {"node": {"id": "n", "type": node_type, "config": config}, "input": previous, "run_input": {},
            "node_outputs": outputs or {}, "labels": labels or {}, "run": {"workflow_id": "wf-blocks"}}


async def test_clean_then_rules_on_the_previous_blocks_rows():
    cleaned = (await execute_node(_request("clean_table", {"steps": [{"op": "dedupe", "by": "id"}]}, QUERY_OUTPUT)))
    rows = cleaned["outputs"]["main"]
    assert rows["row_count"] == 2 and rows["removed"] == 1
    checked = await execute_node(_request("check_rules", {"today": "2026-11-12", "id_field": "id", "rules": [
        {"name": "Large", "conditions": [{"field": "amount", "op": "gt", "value": 100000}], "severity": "high"},
        {"name": "Old", "conditions": [{"field": "due", "op": "older_than_days", "value": 60}]}]}, rows))
    out = checked["outputs"]["main"]
    assert out["violation_count"] == 2 and [v["record"] for v in out["violations"]] == [1, 1]


async def test_reconcile_two_named_blocks():
    outputs = {"bank": {"rows": [{"ref": "UTR1", "amt": 100}, {"ref": "UTR2", "amt": 50}]},
               "books": {"rows": [{"utr": "utr-1", "amount": 100}]}}
    result = await execute_node(_request("reconcile", {
        "left_rows": '{{ $node["Bank"].json.rows }}', "right_rows": '{{ $node["Books"].json.rows }}',
        "left_key": "ref", "right_key": "utr", "left_amount": "amt", "right_amount": "amount",
        "left_name": "bank", "right_name": "books"}, outputs=outputs, labels={"bank": "Bank", "books": "Books"}))
    out = result["outputs"]["main"]
    assert out["summary"] == {"matched": 1, "amount_mismatch": 0, "only_in_bank": 1, "only_in_books": 0, "duplicates": 0}


async def test_missing_rows_is_a_clear_error():
    with pytest.raises(ApplicationError, match="No rows to work on"):
        await execute_node(_request("check_rules", {"rules": [{"name": "x", "field": "a", "op": "empty"}]}, None))
