# Temporal Workflow Activities

> 87 nodes · cohesion 0.06

## Key Concepts

- **workflow.py** (53 connections) — `Hephaestus/apps/worker/workflow.py`
- **uuid** (36 connections)
- **test_memory.py** (33 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- **test_events.py** (29 connections) — `Hephaestus/apps/worker/tests/test_events.py`
- **worker/main.py** (27 connections) — `Hephaestus/apps/worker/main.py`
- **llm_chat()** (26 connections) — `Hephaestus/apps/worker/activities.py`
- **checkpoint_state()** (25 connections) — `Hephaestus/apps/worker/activities.py`
- **asyncio** (24 connections)
- **emit_events()** (24 connections) — `Hephaestus/apps/worker/activities.py`
- **test_files_node.py** (22 connections) — `Hephaestus/apps/worker/tests/test_files_node.py`
- **test_workflow.py** (19 connections) — `Hephaestus/apps/worker/tests/test_workflow.py`
- **AgentWorkflow** (19 connections) — `Hephaestus/apps/worker/workflow.py`
- **with_worker()** (18 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- **main()** (17 connections) — `Hephaestus/apps/worker/main.py`
- **save_memory()** (16 connections) — `Hephaestus/apps/worker/activities.py`
- **load_memory()** (14 connections) — `Hephaestus/apps/worker/activities.py`
- **mcp_list_tools()** (14 connections) — `Hephaestus/apps/worker/activities.py`
- **run()** (14 connections) — `Hephaestus/apps/worker/tests/test_events.py`
- **test_retry_checkpoint_skips_finished_nodes_and_reuses_their_output()** (12 connections) — `Hephaestus/apps/worker/tests/test_events.py`
- **defn** (11 connections)
- **save_summary()** (11 connections) — `Hephaestus/apps/worker/activities.py`
- **chat()** (11 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- **fire_schedule_trigger()** (9 connections) — `Hephaestus/apps/worker/activities.py`
- **router_prepare()** (9 connections) — `Hephaestus/apps/worker/activities.py`
- **chat_graph()** (9 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- *... and 62 more nodes in this community*

## Relationships

- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (47 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (37 shared connections)
- [Agent Loop Runtime](Agent_Loop_Runtime.md) (34 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (18 shared connections)
- [Agent Node Tests](Agent_Node_Tests.md) (13 shared connections)
- [Multi-Agent Delegation Tests](Multi-Agent_Delegation_Tests.md) (12 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (9 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (8 shared connections)
- [Object Count Requests](Object_Count_Requests.md) (5 shared connections)
- [Core API Tests](Core_API_Tests.md) (4 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (4 shared connections)
- [App Chart Tests](App_Chart_Tests.md) (4 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/test_teams.py`
- `Hephaestus/apps/worker/activities.py`
- `Hephaestus/apps/worker/api_client.py`
- `Hephaestus/apps/worker/main.py`
- `Hephaestus/apps/worker/tests/test_events.py`
- `Hephaestus/apps/worker/tests/test_files_node.py`
- `Hephaestus/apps/worker/tests/test_memory.py`
- `Hephaestus/apps/worker/tests/test_workflow.py`
- `Hephaestus/apps/worker/workflow.py`

## Audit Trail

- EXTRACTED: 386 (81%)
- INFERRED: 90 (19%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*