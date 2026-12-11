"""Integration settings typed the way people type them are accepted (Save) and sent correctly (Run)."""

import pytest

from agentforge_core import builtin_nodes  # noqa: F401 - registers the connectors
from agentforge_core.connectors import build_request, get_connector, list_connectors
from agentforge_core.human_input import notion_properties, read_value
from agentforge_core.registry import validate_node_config


@pytest.mark.parametrize("kind,typed,expected", [
    ("integer", "10 results", 10), ("integer", "#42", 42), ("integer", "ten", 10), ("integer", "five results", 5), ("integer", "1,000", 1000),
    ("integer", "2.5", "2.5"), ("number", "9.5", 9.5), ("boolean", "yes", True), ("boolean", "Off", False),
    ("array", "bug, urgent", ["bug", "urgent"]), ("array", '["bug"]', ["bug"]), ("array", "- a\n- b", ["a", "b"]),
    ("object", "Name: Ada, Score: 9", {"Name": "Ada", "Score": 9}),
    ("object", "Name: Smith, John\nZip: 007", {"Name": "Smith, John", "Zip": "007"}),
    ("object", '{"a": 1}', {"a": 1}), ("rows", "Ada, 9\nBob, 7", [["Ada", "9"], ["Bob", "7"]]),
    ("rows", "Ada\t9", [["Ada", "9"]]), ("integer", "{{ $input.n }}", "{{ $input.n }}"),
])
def test_typed_values_become_the_type_the_field_needs(kind, typed, expected):
    assert read_value(kind, typed) == expected


def test_every_action_accepts_plain_typed_settings():
    plain = {"integer": "5 please", "number": "9.5", "boolean": "yes", "array": "one, two",
             "object": "key: value", "rows": "a, b", "string": "hello", "text": "Hi team"}
    for connector in list_connectors():
        for action in connector.actions:
            config = {"action": action.id, **({"credential_id": 1} if connector.needs_key else {})}
            for f in action.fields:
                config[f.name] = f.enum[0] if f.enum else plain[f.type]
            if connector.id == "gmail":
                config.update({k: "Ada <ada@example.com>" for k in ("to", "cc", "bcc") if k in config})
            assert validate_node_config(connector.id, config) == [], (connector.id, action.id)
            build_request(connector, config)


def test_pasted_links_are_read():
    gh = build_request(get_connector("github"), {"action": "create_issue", "owner": "https://github.com/octocat/hello-world",
                                                 "repo": "", "title": "Bug", "labels": "bug, urgent"})
    assert gh["url"].endswith("/repos/octocat/hello-world/issues") and gh["json"]["labels"] == ["bug", "urgent"]
    notion = build_request(get_connector("notion"), {
        "action": "create_page", "properties": "Name: Report",
        "database_id": "https://www.notion.so/team/Tasks-0123456789abcdef0123456789abcdef?v=99"})
    assert notion["json"]["parent"]["database_id"] == "0123456789abcdef0123456789abcdef"


def test_notion_plain_values_use_the_database_columns():
    columns = {"Name": {"type": "title"}, "Status": {"type": "status"}, "Points": {"type": "number"},
               "Tags": {"type": "multi_select"}, "Done": {"type": "checkbox"}}
    assert notion_properties(columns, {"name": "Report", "Status": "Done", "Points": "3", "Tags": "a, b", "Done": "yes"}) == {
        "Name": {"title": [{"text": {"content": "Report"}}]}, "Status": {"status": {"name": "Done"}},
        "Points": {"number": 3}, "Tags": {"multi_select": [{"name": "a"}, {"name": "b"}]}, "Done": {"checkbox": True}}
    with pytest.raises(ValueError, match="no column “Owner”"):
        notion_properties(columns, {"Owner": "Ada"})
