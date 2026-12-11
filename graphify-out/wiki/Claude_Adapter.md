# Claude Adapter

> 21 nodes · cohesion 0.11

## Key Concepts

- **test_claude_adapter.py** (13 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **chat()** (9 connections) — `Hephaestus/apps/worker/claude_adapter.py`
- **claude_adapter.py** (7 connections) — `Hephaestus/apps/worker/claude_adapter.py`
- **RetryableClaudeError** (6 connections) — `Hephaestus/apps/worker/claude_adapter.py`
- **test_the_sdk_call_and_error_mapping()** (6 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **_resp()** (2 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **create()** (2 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **types** (2 connections)
- **Any** (1 connections)
- **RuntimeError** (1 connections)
- **Native Claude support (platform gap 8a): AI blocks and agents call Claude…** (1 connections) — `Hephaestus/apps/worker/claude_adapter.py`
- **Rate limit, overload, server or connection error - safe to retry.** (1 connections) — `Hephaestus/apps/worker/claude_adapter.py`
- **One Claude call through the official SDK. Raises RetryableClaudeError (retry)…** (1 connections) — `Hephaestus/apps/worker/claude_adapter.py`
- **Native Claude (gap 8a): the translation between the worker's chat format and…** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **test_a_refusal_becomes_a_clear_message()** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **test_claude_blocks_are_sent_back_unchanged()** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **test_claude_keys_are_recognised()** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **test_system_tools_and_tool_results_are_translated()** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **close()** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **__init__()** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`
- **model_dump()** (1 connections) — `Hephaestus/apps/worker/tests/test_claude_adapter.py`

## Relationships

- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (5 shared connections)
- [Claude Chat API](Claude_Chat_API.md) (3 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (1 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [Fake Claude Client](Fake_Claude_Client.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/claude_adapter.py`
- `Hephaestus/apps/worker/tests/test_claude_adapter.py`

## Audit Trail

- EXTRACTED: 36 (97%)
- INFERRED: 1 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*