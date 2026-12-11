# Agent SQL Rules

> 29 nodes · cohesion 0.13

## Key Concepts

- **agent_rules.py** (16 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **test_no_ai_sql.py** (12 connections) — `Hephaestus/apps/core/tests/test_no_ai_sql.py`
- **agent_sql_tools()** (9 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **check_query_was_written_by_a_person()** (8 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **Any** (8 connections)
- **query_is_saved()** (8 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **is_ai_sql_tool()** (7 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **saved_queries()** (7 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **_agent_tools()** (6 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **agent_write_tools()** (6 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **normalise_sql()** (6 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **_template_pattern()** (5 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **test_only_queries_a_person_saved_may_run()** (5 connections) — `Hephaestus/apps/core/tests/test_no_ai_sql.py`
- **walk()** (4 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **_agent()** (4 connections) — `Hephaestus/apps/core/tests/test_no_ai_sql.py`
- **_agent_nodes()** (3 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **test_an_agent_tool_that_lets_the_ai_write_sql_is_refused_at_save()** (3 connections) — `Hephaestus/apps/core/tests/test_no_ai_sql.py`
- **test_run_start_finds_ai_sql_tools_in_sub_agents_too()** (3 connections) — `Hephaestus/apps/core/tests/test_no_ai_sql.py`
- **test_a_workflow_that_gives_an_agent_a_write_tool_cannot_start()** (2 connections) — `Hephaestus/apps/api/tests/test_update_records.py`
- **AI agents never write queries: a workflow may run only SQL a person saved in it…** (1 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **Rule: AI agents only READ company data. They never change a database. Reading…** (1 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **A saved query with {{ ... }} fill-ins -> a pattern where each fill-in may only…** (1 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **True when `sql` is one of the queries a person saved in the workflow (fill-ins:…** (1 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **Labels of write tools given to an AI agent anywhere in the workflow, e.g. ['Lab…** (1 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- **A database tool whose SQL the AI would write: action 'query' (the default) with…** (1 connections) — `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- *... and 4 more nodes in this community*

## Relationships

- [Built-in Node Specs](Built-in_Node_Specs.md) (6 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (4 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (2 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (2 shared connections)
- [Data Source Routes](Data_Source_Routes.md) (1 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (1 shared connections)
- [Record Update Approvals](Record_Update_Approvals.md) (1 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (1 shared connections)
- [Agent Loop Runtime](Agent_Loop_Runtime.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/data_sources.py`
- `Hephaestus/apps/api/tests/test_update_records.py`
- `Hephaestus/apps/core/agentforge_core/agent_rules.py`
- `Hephaestus/apps/core/tests/test_no_ai_sql.py`

## Audit Trail

- EXTRACTED: 72 (95%)
- INFERRED: 4 (5%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*