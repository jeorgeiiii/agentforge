"""MCP connectors: only read-only tools are offered; naming and config checks."""
from agentforge_core.mcp import function_name, offered_tools, validate_mcp_tool_config

TOOLS = [
    {"name": "search_contacts", "annotations": {"readOnlyHint": True}},
    {"name": "get_deal", "annotations": {"readOnlyHint": True}},
    {"name": "delete_contact", "annotations": {"readOnlyHint": False, "destructiveHint": True}},
    {"name": "update_deal"},                                                       # no hint = not read-only
    {"name": "tricky", "annotations": {"readOnlyHint": True, "destructiveHint": True}},
]


def test_only_read_only_tools_are_offered():
    offered, hidden = offered_tools(TOOLS, None)
    assert [t["name"] for t in offered] == ["search_contacts", "get_deal"]
    assert len(hidden) == 3 and all("agents only read" in h for h in hidden)
    narrowed, _ = offered_tools(TOOLS, ["get_deal", "delete_contact"])
    assert [t["name"] for t in narrowed] == ["get_deal"]                          # listing a write tool doesn't allow it


def test_names_and_config():
    assert function_name("crm", "search contacts!") == "crm__search_contacts_"
    assert len(function_name("x" * 40, "y" * 40)) == 64
    assert validate_mcp_tool_config({"credential_id": 3, "tools": ["a"]}) == []
    assert validate_mcp_tool_config({"tools": "a"}) != [] and validate_mcp_tool_config({}) != []
