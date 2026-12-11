"""#2 Read documents - field settings and the 'every value must be in the document' check."""

import json

import pytest

from agentforge_core.builtin_nodes import register_builtin_nodes
from agentforge_core.document_blocks import normalise_fields, parse_fields
from agentforge_core.registry import validate_node_config

TEXT = "INVOICE  No. INV-1042\nDate: 12/11/2026\nTotal due: $1,250.00"


def test_fields_from_names_or_descriptions():
    assert normalise_fields("invoice_number, total") == [{"name": "invoice_number", "description": ""},
                                                         {"name": "total", "description": ""}]
    assert normalise_fields([{"name": "dob", "description": "date of birth"}])[0]["description"] == "date of birth"
    for bad in ([], ["bad name"], ["a", "A"]):
        with pytest.raises(ValueError):
            normalise_fields(bad)


def test_values_are_checked_against_the_document_text():
    answer = json.dumps({"fields": {"invoice_number": {"value": "INV-1042", "quote": "No. INV-1042"},
                                    "total": {"value": "$1,250.00", "quote": "Total due:   $1,250.00"},  # spacing differs
                                    "due_date": {"value": "30/11/2026", "quote": "Due 30/11/2026"}},     # invented
                         "notes": "no due date printed"})
    fields = normalise_fields(["invoice_number", "total", "due_date", "po_number"])
    values, warnings, notes = parse_fields(answer, fields, TEXT)
    assert values["invoice_number"]["verified"] and values["total"]["verified"]
    assert not values["due_date"]["verified"] and values["po_number"]["value"] is None
    assert warnings == ["due_date: '30/11/2026' was not found in the document - check it",
                        "not in the document: po_number"]
    assert notes == "no due date printed"


def test_block_settings_are_checked_when_saved():
    register_builtin_nodes()
    errors = validate_node_config("read_document", {"file": 1, "action": "extract", "fields": []})
    assert any("AI model" in e for e in errors) and any("List the fields" in e for e in errors)
    assert validate_node_config("read_document", {"file": 1}) == []
