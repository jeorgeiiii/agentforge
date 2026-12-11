"""The ontology: object types, properties, links and where each type lives (spec part 3, slice 3a)."""
import copy

import pytest

from agentforge_core.business_concepts import CONCEPTS
from agentforge_core.ontology import seed_from_concepts, validate_ontology


def _small():
    return {"types": {
        "patient": {"label": "Patients", "key": "id", "properties": {
            "id": {"type": "id"}, "name": {"type": "text", "sensitive": True, "mask": "initials"}}},
        "appointment": {"label": "Appointments", "key": "id", "properties": {
            "id": {"type": "id"}, "patient": {"type": "id"}, "start": {"type": "datetime"}},
            "mappings": [{"data_source_id": 3, "table": "appts", "columns": {"id": "appt_id", "patient": "mrn"}}]}},
        "links": [{"name": "appointment_patient", "from": "appointment", "to": "patient", "via": "patient"}]}


def test_seed_holds_every_concept_and_is_complete():
    seed = seed_from_concepts()
    assert set(seed["types"]) == set(CONCEPTS)
    cleaned, warnings = validate_ontology(seed, complete=True)
    assert set(cleaned["types"]) == set(CONCEPTS)
    links = {(link["from"], link["via"], link["to"]) for link in cleaned["links"]}
    assert ("appointment", "patient", "patient") in links and ("referral", "patient", "patient") in links
    assert ("lab_result", "order", "lab_order") in links  # a lab result's order is the LAB order, not a sales order
    assert not any(f == "vendor" and v == "bank_account" for f, v, _ in links)  # the vendor's own account number
    assert cleaned["types"]["vendor"]["properties"]["bank_account"]["type"] == "text"
    patient = cleaned["types"]["patient"]["properties"]
    assert patient["name"]["mask"] == "initials" and patient["date_of_birth"]["mask"] == "age"
    assert cleaned["types"]["appointment"]["properties"]["start"]["type"] == "datetime"
    assert cleaned["types"]["invoice"]["properties"]["amount"]["type"] == "number"
    assert any("no database" in w for w in warnings)  # nothing is mapped yet


def test_small_ontology_is_valid():
    cleaned, _ = validate_ontology(_small(), complete=True)
    assert cleaned["types"]["appointment"]["mappings"][0]["columns"] == {"id": "appt_id", "patient": "mrn"}


@pytest.mark.parametrize("change, message", [
    (lambda o: o["types"].__setitem__("Bad Name", {"properties": {}}), "name"),
    (lambda o: o["types"]["patient"]["properties"].__setitem__("x", {"type": "money"}), "type"),
    (lambda o: o["types"]["patient"]["properties"]["name"].__setitem__("mask", "scramble"), "mask"),
    (lambda o: o["types"]["patient"].__setitem__("key", "mrn"), "key"),
    (lambda o: o["links"][0].__setitem__("to", "visit"), "visit"),
    (lambda o: o["links"][0].__setitem__("via", "clinic"), "clinic"),
    (lambda o: o["types"]["appointment"]["mappings"].append(
        {"data_source_id": 3, "table": "other", "columns": {}}), "once"),
    (lambda o: o["types"]["appointment"]["mappings"][0]["columns"].__setitem__("room", "room_no"), "room"),
    (lambda o: o["types"]["appointment"]["mappings"][0].__setitem__("data_source_id", "3; drop"), "data_source_id"),
    (lambda o: o["links"].append(dict(o["links"][0])), "twice"),
])
def test_problems_are_named(change, message):
    broken = copy.deepcopy(_small())
    change(broken)
    with pytest.raises(ValueError, match=message):
        validate_ontology(broken, complete=True)


def test_a_draft_may_be_unfinished():
    draft = copy.deepcopy(_small())
    draft["types"]["patient"].pop("key")
    draft["links"][0]["to"] = "visit"
    validate_ontology(draft, complete=False)
    with pytest.raises(ValueError):
        validate_ontology(draft, complete=True)


def test_objects_block_needs_fixed_types():
    from agentforge_core.builtin_nodes import AGENT_TOOL_NODE_TYPES, register_builtin_nodes, validate_agent_config
    from agentforge_core.registry import validate_node_config
    register_builtin_nodes()
    assert "objects" in AGENT_TOOL_NODE_TYPES
    assert validate_node_config("objects", {"types": ["patient", "referral"], "request": {"action": "find", "type": "patient"}}) == []
    for bad in ({"types": "patient"}, {"types": []}, {"types": ["{{ input.t }}"]}, {}):
        assert validate_node_config("objects", bad), bad
    tool = {"name": "records", "node": {"type": "objects", "config": {"types": ["patient"]}}}
    assert validate_agent_config({"tools": [tool]}) == []
    assert validate_agent_config({"tools": [{"name": "r", "node": {"type": "objects", "config": {}}}]})


# ----------------------------------------------------------------- slice 3b: actions
def _with_actions(actions):
    onto = copy.deepcopy(_small())
    onto["types"]["appointment"]["properties"]["status"] = {"type": "text"}
    onto["types"]["appointment"]["properties"]["note"] = {"type": "text"}
    onto["types"]["appointment"]["mappings"][0]["columns"].update({"status": "status", "note": "note", "start": "start_at"})
    onto["types"]["appointment"]["actions"] = actions
    return onto


def test_actions_are_valid():
    cleaned, _ = validate_ontology(_with_actions([
        {"name": "cancel", "label": "Cancel visit", "kind": "update", "set": {"status": "cancelled"},
         "inputs": [{"property": "note", "required": True}], "approval": False, "confirm": "Cancel this visit?"},
        {"name": "book", "kind": "create", "inputs": [{"property": "patient", "required": True}, {"property": "start"}],
         "set": {"status": "booked"}}]), complete=True)
    cancel, book = cleaned["types"]["appointment"]["actions"]
    assert cancel["approval"] is False and cancel["inputs"] == [{"property": "note", "required": True}]
    assert book["approval"] is True and book["label"] == "Book"  # approval is the default


@pytest.mark.parametrize("action, message", [
    ({"name": "Bad Name", "kind": "update"}, "name"),
    ({"name": "x", "kind": "delete"}, "kind"),
    ({"name": "x", "kind": "update", "set": {"room": "1"}}, "room"),
    ({"name": "x", "kind": "update", "set": {"id": 5}}, "key"),
    ({"name": "x", "kind": "update", "inputs": [{"property": "id"}]}, "key"),
    ({"name": "x", "kind": "update", "set": {"status": {"nested": 1}}}, "value"),
    ({"name": "x", "kind": "update", "set": {"status": "a"}, "inputs": [{"property": "status"}]}, "both"),
    ({"name": "x", "kind": "update"}, "change"),
])
def test_bad_actions_are_named(action, message):
    with pytest.raises(ValueError, match=message):
        validate_ontology(_with_actions([action]), complete=True)


def test_an_action_needs_plain_mapped_columns():
    onto = _with_actions([{"name": "x", "kind": "update", "set": {"status": "done"}}])
    onto["types"]["appointment"]["mappings"][0]["columns"]["status"] = "upper(status)"
    with pytest.raises(ValueError, match="expression"):
        validate_ontology(onto, complete=True)
    unmapped = _with_actions([{"name": "x", "kind": "update", "set": {"status": "done"}}])
    del unmapped["types"]["appointment"]["mappings"][0]["columns"]["status"]
    with pytest.raises(ValueError, match="not mapped"):
        validate_ontology(unmapped, complete=True)
    too_many = _with_actions([{"name": f"a{i}", "kind": "update", "set": {"status": "x"}} for i in range(21)])
    with pytest.raises(ValueError, match="20"):
        validate_ontology(too_many, complete=True)
