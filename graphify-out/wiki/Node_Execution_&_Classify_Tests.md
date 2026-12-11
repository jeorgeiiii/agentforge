# Node Execution & Classify Tests

> 117 nodes · cohesion 0.03

## Key Concepts

- **execute_node()** (72 connections) — `Hephaestus/apps/worker/activities.py`
- **pathlib** (53 connections)
- **httpx** (47 connections)
- **sys** (32 connections)
- **test_llm_node.py** (22 connections) — `Hephaestus/apps/worker/tests/test_llm_node.py`
- **worker/tests/test_connectors.py** (20 connections) — `Hephaestus/apps/worker/tests/test_connectors.py`
- **test_classify_node.py** (14 connections) — `Hephaestus/apps/worker/tests/test_classify_node.py`
- **test_consent_node.py** (13 connections) — `Hephaestus/apps/worker/tests/test_consent_node.py`
- **test_draft_node.py** (12 connections) — `Hephaestus/apps/worker/tests/test_draft_node.py`
- **test_knowledge_node.py** (12 connections) — `Hephaestus/apps/worker/tests/test_knowledge_node.py`
- **test_objects_node.py** (12 connections) — `Hephaestus/apps/worker/tests/test_objects_node.py`
- **_default_tool_parameters()** (12 connections) — `Hephaestus/apps/worker/workflow.py`
- **test_data_blocks_node.py** (11 connections) — `Hephaestus/apps/worker/tests/test_data_blocks_node.py`
- **test_summarise_node.py** (11 connections) — `Hephaestus/apps/worker/tests/test_summarise_node.py`
- **_default_tool_description()** (10 connections) — `Hephaestus/apps/worker/workflow.py`
- **_request()** (9 connections) — `Hephaestus/apps/worker/tests/test_connectors.py`
- **test_quota_worker.py** (9 connections) — `Hephaestus/apps/worker/tests/test_quota_worker.py`
- **test_update_records_node.py** (9 connections) — `Hephaestus/apps/worker/tests/test_update_records_node.py`
- **test_client.py** (9 connections) — `Hephaestus/demo/tests/test_client.py`
- **test_schedule_node.py** (7 connections) — `Hephaestus/apps/worker/tests/test_schedule_node.py`
- **is_connector()** (6 connections) — `Hephaestus/apps/core/agentforge_core/connectors.py`
- **ConnectorRetryableError** (6 connections) — `Hephaestus/apps/worker/activities.py`
- **knowledge_tool_config()** (6 connections) — `Hephaestus/apps/worker/workflow.py`
- **objects_tool_config()** (6 connections) — `Hephaestus/apps/worker/workflow.py`
- **_api()** (6 connections) — `Hephaestus/demo/tests/test_client.py`
- *... and 92 more nodes in this community*

## Relationships

- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (37 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (29 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (26 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (22 shared connections)
- [Agent Loop Runtime](Agent_Loop_Runtime.md) (13 shared connections)
- [Physician App Definition](Physician_App_Definition.md) (13 shared connections)
- [FHIR Client](FHIR_Client.md) (6 shared connections)
- [Integrations Catalog](Integrations_Catalog.md) (5 shared connections)
- [Document Text Extraction](Document_Text_Extraction.md) (5 shared connections)
- [Agent Node Tests](Agent_Node_Tests.md) (5 shared connections)
- [Multi-Agent Delegation Tests](Multi-Agent_Delegation_Tests.md) (5 shared connections)
- [Built-in Node Specs](Built-in_Node_Specs.md) (4 shared connections)

## Source Files

- `Hephaestus/apps/core/agentforge_core/connectors.py`
- `Hephaestus/apps/worker/activities.py`
- `Hephaestus/apps/worker/tests/test_classify_node.py`
- `Hephaestus/apps/worker/tests/test_connectors.py`
- `Hephaestus/apps/worker/tests/test_consent_node.py`
- `Hephaestus/apps/worker/tests/test_create_task_node.py`
- `Hephaestus/apps/worker/tests/test_data_blocks_node.py`
- `Hephaestus/apps/worker/tests/test_draft_node.py`
- `Hephaestus/apps/worker/tests/test_knowledge_node.py`
- `Hephaestus/apps/worker/tests/test_llm_node.py`
- `Hephaestus/apps/worker/tests/test_objects_node.py`
- `Hephaestus/apps/worker/tests/test_quota_worker.py`
- `Hephaestus/apps/worker/tests/test_schedule_node.py`
- `Hephaestus/apps/worker/tests/test_summarise_node.py`
- `Hephaestus/apps/worker/tests/test_update_records_node.py`
- `Hephaestus/apps/worker/workflow.py`
- `Hephaestus/demo/tests/conftest.py`
- `Hephaestus/demo/tests/test_client.py`

## Audit Trail

- EXTRACTED: 381 (89%)
- INFERRED: 46 (11%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*