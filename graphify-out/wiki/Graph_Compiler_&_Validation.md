# Graph Compiler & Validation

> 68 nodes · cohesion 0.08

## Key Concepts

- **test_core.py** (47 connections) — `Hephaestus/apps/core/tests/test_core.py`
- **compile_graph()** (43 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **agentforge_core/compiler.py** (42 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **agentforge_core/registry.py** (31 connections) — `Hephaestus/apps/core/agentforge_core/registry.py`
- **Any** (16 connections)
- **validate_graph()** (14 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **get_node_type()** (14 connections) — `Hephaestus/apps/core/agentforge_core/registry.py`
- **NodeTypeSpec** (13 connections) — `Hephaestus/apps/core/agentforge_core/registry.py`
- **GraphValidationError** (11 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **_nodes()** (10 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **_as_dict()** (9 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **detect_cycles()** (9 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **resolve_node_types()** (9 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **_spec_or_none()** (9 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **topological_sort()** (9 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **_expression_errors()** (8 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **extract_start_node()** (8 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **_normalised_edges()** (8 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **merge_branches()** (8 connections) — `Hephaestus/apps/core/agentforge_core/runtime.py`
- **final_output()** (7 connections) — `Hephaestus/apps/core/agentforge_core/runtime.py`
- **Any** (7 connections)
- **_simulate()** (7 connections) — `Hephaestus/apps/core/tests/test_core.py`
- **test_cycles_detected_and_rejected()** (7 connections) — `Hephaestus/apps/core/tests/test_core.py`
- **compute_graph_hash()** (6 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- **extract_end_nodes()** (6 connections) — `Hephaestus/apps/core/agentforge_core/compiler.py`
- *... and 43 more nodes in this community*

## Relationships

- [Expression Evaluator](Expression_Evaluator.md) (31 shared connections)
- [Integrations Catalog](Integrations_Catalog.md) (12 shared connections)
- [Built-in Node Specs](Built-in_Node_Specs.md) (9 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (9 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (7 shared connections)
- [Agent Node Tests](Agent_Node_Tests.md) (7 shared connections)
- [Agent Loop Runtime](Agent_Loop_Runtime.md) (6 shared connections)
- [Config Validators](Config_Validators.md) (5 shared connections)
- [Conversation Memory Storage](Conversation_Memory_Storage.md) (5 shared connections)
- [Hephaestus Graph Assistant](Hephaestus_Graph_Assistant.md) (4 shared connections)
- [Multi-Agent Delegation Tests](Multi-Agent_Delegation_Tests.md) (4 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/core/agentforge_core/compiler.py`
- `Hephaestus/apps/core/agentforge_core/registry.py`
- `Hephaestus/apps/core/agentforge_core/runtime.py`
- `Hephaestus/apps/core/tests/test_core.py`
- `Hephaestus/apps/worker/workflow.py`

## Audit Trail

- EXTRACTED: 270 (90%)
- INFERRED: 29 (10%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*