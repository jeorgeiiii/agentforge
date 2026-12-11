# Hephaestus Graph Assistant

> 29 nodes · cohesion 0.15

## Key Concepts

- **app/hephaestus.py** (32 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **stream_suggest_graph()** (13 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **build_hephaestus_context()** (11 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **edit_graph_from_prompt()** (10 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **fix_failed_run()** (10 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **Any** (10 connections)
- **_chat()** (9 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **validate_generated_graph()** (9 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **apply_graph_patch()** (8 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **_extract_json()** (8 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **generate_valid_graph()** (8 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **explain_node()** (6 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **_provider()** (6 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **suggest_graph()** (6 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **HephaestusError** (5 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **_node_catalogue()** (4 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **test_assistant_uses_claude_when_its_key_is_set()** (3 connections) — `Hephaestus/apps/api/tests/test_claude_chat.py`
- **agentforge_core** (2 connections)
- **Exception** (1 connections)
- **Cluster 10 - AI Hephaestus: generate, edit, explain and repair graphs. All…** (1 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **Assemble system + user messages: node docs, rules, current graph, selected node…** (1 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **Free-form answer for a prompt (kept compatible with the original endpoint).** (1 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **Same as suggest_graph but streams tokens as SSE events.** (1 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **Compile a model-generated graph; returns errors ([] when it is runnable).** (1 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- **Generate a graph and self-repair: compiler errors are sent back to the model to…** (1 connections) — `Hephaestus/apps/api/app/hephaestus.py`
- *... and 4 more nodes in this community*

## Relationships

- [Hephaestus API Routes](Hephaestus_API_Routes.md) (10 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (8 shared connections)
- [LLM Relay Streaming](LLM_Relay_Streaming.md) (4 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (4 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (4 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (3 shared connections)
- [Claude Chat API](Claude_Chat_API.md) (3 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (2 shared connections)
- [Graph Versions & Sharing](Graph_Versions_&_Sharing.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (2 shared connections)
- [Fake Claude Client](Fake_Claude_Client.md) (2 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/hephaestus.py`
- `Hephaestus/apps/api/tests/test_claude_chat.py`

## Audit Trail

- EXTRACTED: 105 (96%)
- INFERRED: 4 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*