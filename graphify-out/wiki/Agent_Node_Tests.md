# Agent Node Tests

> 45 nodes · cohesion 0.09

## Key Concepts

- **test_agent_node.py** (43 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **run()** (16 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **agent_graph()** (14 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **final()** (11 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_answer_cut_off_by_the_token_limit_gets_a_second_chance()** (10 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **tool_call()** (9 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **fit_request()** (8 connections) — `Hephaestus/apps/worker/workflow.py`
- **compact_tool_results()** (7 connections) — `Hephaestus/apps/worker/workflow.py`
- **_request_tokens()** (7 connections) — `Hephaestus/apps/worker/workflow.py`
- **model()** (6 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_agent_runs_only_the_query_a_person_saved()** (6 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_sending_tools_need_allow_writes_and_fixed_fields_win()** (6 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **services()** (5 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_agent_calls_tool_then_answers()** (5 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_agent_uses_an_integration_tool_and_cannot_change_fixed_settings()** (5 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_max_steps_stops_a_looping_agent_but_still_answers()** (5 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_parallel_tool_calls_run_together()** (5 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_tool_errors_go_back_to_the_model_not_the_run()** (5 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **company_api()** (4 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **handler()** (4 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_token_budget_stops_the_agent()** (4 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **fixture** (3 connections)
- **test_agent_config_is_validated_at_compile_time()** (3 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_an_agent_tool_that_would_let_the_ai_write_sql_is_refused()** (3 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- **test_database_tool_needs_a_database_and_action()** (3 connections) — `Hephaestus/apps/worker/tests/test_agent_node.py`
- *... and 20 more nodes in this community*

## Relationships

- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (13 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (7 shared connections)
- [Agent Loop Runtime](Agent_Loop_Runtime.md) (6 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (5 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)
- [Fake Claude Client](Fake_Claude_Client.md) (2 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/tests/test_agent_node.py`
- `Hephaestus/apps/worker/workflow.py`

## Audit Trail

- EXTRACTED: 110 (84%)
- INFERRED: 21 (16%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*