# Agent Loop Runtime

> 61 nodes · cohesion 0.07

## Key Concepts

- **RunGraphWorkflow** (36 connections) — `Hephaestus/apps/worker/workflow.py`
- **Any** (31 connections)
- **._run_tool()** (19 connections) — `Hephaestus/apps/worker/workflow.py`
- **.run()** (18 connections) — `Hephaestus/apps/worker/workflow.py`
- **AgentLoop** (16 connections) — `Hephaestus/apps/worker/workflow.py`
- **._maybe_summarize()** (14 connections) — `Hephaestus/apps/worker/workflow.py`
- **._run_node()** (13 connections) — `Hephaestus/apps/worker/workflow.py`
- **.run_router()** (13 connections) — `Hephaestus/apps/worker/workflow.py`
- **_error_message()** (11 connections) — `Hephaestus/apps/worker/workflow.py`
- **._load_history()** (9 connections) — `Hephaestus/apps/worker/workflow.py`
- **.execute_graph_workflow()** (9 connections) — `Hephaestus/apps/worker/workflow.py`
- **EventOutbox** (8 connections) — `Hephaestus/apps/worker/workflow.py`
- **node_outputs_for_context()** (7 connections) — `Hephaestus/apps/core/agentforge_core/runtime.py`
- **._memory_settings()** (7 connections) — `Hephaestus/apps/worker/workflow.py`
- **._run_sub_agent()** (7 connections) — `Hephaestus/apps/worker/workflow.py`
- **._save_exchange()** (7 connections) — `Hephaestus/apps/worker/workflow.py`
- **._emit()** (7 connections) — `Hephaestus/apps/worker/workflow.py`
- **.run_agent()** (7 connections) — `Hephaestus/apps/worker/workflow.py`
- **._event()** (6 connections) — `Hephaestus/apps/worker/workflow.py`
- **._memory_key()** (6 connections) — `Hephaestus/apps/worker/workflow.py`
- **._checkpoint()** (6 connections) — `Hephaestus/apps/worker/workflow.py`
- **._execute_activity()** (6 connections) — `Hephaestus/apps/worker/workflow.py`
- **.pause_for_approval()** (6 connections) — `Hephaestus/apps/worker/workflow.py`
- **._charge()** (5 connections) — `Hephaestus/apps/worker/workflow.py`
- **.run()** (5 connections) — `Hephaestus/apps/worker/workflow.py`
- *... and 36 more nodes in this community*

## Relationships

- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (34 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (13 shared connections)
- [Conversation Memory Storage](Conversation_Memory_Storage.md) (7 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (6 shared connections)
- [Expression Evaluator](Expression_Evaluator.md) (6 shared connections)
- [Agent Node Tests](Agent_Node_Tests.md) (6 shared connections)
- [Integrations Catalog](Integrations_Catalog.md) (3 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)
- [Multi-Agent Delegation Tests](Multi-Agent_Delegation_Tests.md) (2 shared connections)
- [Agent SQL Rules](Agent_SQL_Rules.md) (1 shared connections)
- [Citation Verification](Citation_Verification.md) (1 shared connections)
- [Workflow Rehearsal Tests](Workflow_Rehearsal_Tests.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/core/agentforge_core/runtime.py`
- `Hephaestus/apps/worker/workflow.py`

## Audit Trail

- EXTRACTED: 167 (77%)
- INFERRED: 51 (23%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*