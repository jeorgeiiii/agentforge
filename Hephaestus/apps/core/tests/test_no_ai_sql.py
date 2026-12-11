"""AI agents never write database queries - not even read-only SELECTs."""
from agentforge_core.agent_rules import agent_sql_tools, normalise_sql, query_is_saved, saved_queries
from agentforge_core.builtin_nodes import validate_agent_config


def _agent(*tools):
    return {"model": "m", "credential_id": 1, "prompt": "p", "tools": list(tools)}


AI_SQL = {"name": "query", "node": {"type": "database", "config": {"data_source_id": 1, "action": "query"}}}
FIXED = {"name": "open_labs", "node": {"type": "database", "config": {"data_source_id": 1, "action": "query",
                                                                       "sql": "SELECT res_id FROM lab_res WHERE reviewed_by IS NULL"}}}
SCHEMA = {"name": "list_tables", "node": {"type": "database", "config": {"data_source_id": 1, "action": "list_tables"}}}
OBJECTS = {"name": "objects", "node": {"type": "objects", "config": {"types": ["lab_result"]}}}


def test_an_agent_tool_that_lets_the_ai_write_sql_is_refused_at_save():
    assert any("can't write database queries" in e for e in validate_agent_config(_agent(AI_SQL)))
    assert validate_agent_config(_agent(FIXED, SCHEMA, OBJECTS)) == []


def test_run_start_finds_ai_sql_tools_in_sub_agents_too():
    sub = {"name": "helper", "node": {"type": "agent", "config": _agent(AI_SQL)}}
    ir = lambda tools: {"nodes": {"a": {"id": "a", "type": "agent", "label": "Desk", "config": _agent(*tools)}}}
    assert agent_sql_tools(ir([FIXED, SCHEMA, OBJECTS])) == []
    assert agent_sql_tools(ir([AI_SQL])) == ["Desk > query"]
    assert agent_sql_tools(ir([sub])) == ["Desk > helper > query"]


def test_only_queries_a_person_saved_may_run():
    definition = {"nodes": [{"id": "find", "type": "database", "config": {"sql": "SELECT * FROM lab_res  WHERE pt_id = {{ $trigger.pt_id }};"}},
                            {"id": "a", "type": "agent", "config": _agent(FIXED)}]}
    saved = saved_queries(definition)
    assert query_is_saved("select res_id from lab_res where reviewed_by is null", saved)          # fixed tool
    assert query_is_saved("SELECT * FROM lab_res WHERE pt_id = 1004", saved)                      # fill-in: a number
    assert query_is_saved("SELECT * FROM lab_res WHERE pt_id = 'P-104'", saved)
    assert not query_is_saved("SELECT * FROM lab_res WHERE pt_id = 1 OR 1=1", saved)              # injected text
    assert not query_is_saved("SELECT * FROM lab_res WHERE pt_id = 1; DROP TABLE lab_res", saved)
    assert not query_is_saved("SELECT email FROM pt_demographics", saved)                         # AI-written
    assert not query_is_saved("", saved)
    quoted = saved_queries({"nodes": [{"type": "database", "config": {"sql": "SELECT * FROM t WHERE name = '{{ $json.name }}'"}}]})
    assert query_is_saved("SELECT * FROM t WHERE name = 'Mary Ann'", quoted)
    assert not query_is_saved("SELECT * FROM t WHERE name = 'x' OR '1'='1'", quoted)
    assert normalise_sql(" SELECT  1 ; ") == "select 1"
