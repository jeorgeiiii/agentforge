# Conversation Memory Storage

> 24 nodes · cohesion 0.14

## Key Concepts

- **agentforge_core/memory.py** (14 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **memory_key()** (12 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **redact_pii()** (10 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **test_memory_api.py** (9 connections) — `Hephaestus/apps/api/tests/test_memory_api.py`
- **estimate_tokens()** (7 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **trim_to_token_budget()** (7 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **_append()** (5 connections) — `Hephaestus/apps/api/tests/test_memory_api.py`
- **test_memory_sessions_respect_permissions()** (5 connections) — `Hephaestus/apps/api/tests/test_memory_api.py`
- **test_memory_helpers()** (5 connections) — `Hephaestus/apps/core/tests/test_core.py`
- **summary_request()** (4 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **test_internal_memory_endpoints_are_worker_only_and_validate_keys()** (3 connections) — `Hephaestus/apps/api/tests/test_memory_api.py`
- **test_list_read_and_clear_sessions()** (3 connections) — `Hephaestus/apps/api/tests/test_memory_api.py`
- **test_summary_replaces_folded_messages()** (3 connections) — `Hephaestus/apps/api/tests/test_memory_api.py`
- **Any** (3 connections)
- **_luhn_ok()** (2 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **card()** (2 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **Cluster 12: memory storage (summary + verbatim tail) and per-graph session…** (1 connections) — `Hephaestus/apps/api/tests/test_memory_api.py`
- **Cluster 12 - chat memory helpers shared by the API and the worker (pure,…** (1 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **Opaque storage key for one agent's conversation in one session of one graph.** (1 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **~4 characters per token, +4 per message for role/formatting overhead.** (1 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **Keep the NEWEST messages that fit in `budget` tokens. The result never starts…** (1 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **Mask emails, payment-card numbers (Luhn-checked) and phone numbers.** (1 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **Chat messages that ask the model to fold `messages` into the running summary.** (1 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`
- **phone()** (1 connections) — `Hephaestus/apps/core/agentforge_core/memory.py`

## Relationships

- [Agent Loop Runtime](Agent_Loop_Runtime.md) (7 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (5 shared connections)
- [Column Masking](Column_Masking.md) (3 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (2 shared connections)
- [Core API Tests](Core_API_Tests.md) (2 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (2 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (2 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (1 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/test_memory_api.py`
- `Hephaestus/apps/core/agentforge_core/memory.py`
- `Hephaestus/apps/core/tests/test_core.py`

## Audit Trail

- EXTRACTED: 51 (80%)
- INFERRED: 13 (20%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*