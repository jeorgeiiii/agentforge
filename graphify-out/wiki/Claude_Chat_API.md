# Claude Chat API

> 24 nodes · cohesion 0.16

## Key Concepts

- **claude_chat.py** (14 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **complete()** (13 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **complete_sync()** (10 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **to_claude()** (10 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **claude_format.py** (9 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **from_claude()** (8 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **_error()** (7 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **Any** (7 connections)
- **.lines()** (6 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **openai_response()** (5 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **_chunk()** (4 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **.__init__()** (4 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **_root()** (4 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **is_claude_key()** (4 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **Any** (4 connections)
- **_text()** (3 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **Exception** (1 connections)
- **Native Claude for the API's own AI features (platform gap 8a): the editor…** (1 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **SDK error -> (HTTP status, OpenAI-style error body); 429 stays 429 so the…** (1 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **Same as complete(), for synchronous service code (the ontology proposal).** (1 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **Claude message format (platform gap 8a), shared by the worker and the API.…** (1 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **A Claude Message (as a dict) -> (OpenAI-style choice, usage).** (1 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **OpenAI-style chat-completions body -> keyword arguments for…** (1 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`
- **flush_results()** (1 connections) — `Hephaestus/apps/core/agentforge_core/claude_format.py`

## Relationships

- [LLM Relay Streaming](LLM_Relay_Streaming.md) (8 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (5 shared connections)
- [Fake Claude Client](Fake_Claude_Client.md) (3 shared connections)
- [Hephaestus Graph Assistant](Hephaestus_Graph_Assistant.md) (3 shared connections)
- [Ontology Service](Ontology_Service.md) (3 shared connections)
- [Claude Adapter](Claude_Adapter.md) (3 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (2 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (1 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (1 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/claude_chat.py`
- `Hephaestus/apps/core/agentforge_core/claude_format.py`

## Audit Trail

- EXTRACTED: 71 (93%)
- INFERRED: 5 (7%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*