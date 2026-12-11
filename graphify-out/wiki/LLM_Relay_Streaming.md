# LLM Relay Streaming

> 15 nodes · cohesion 0.18

## Key Concepts

- **assistant_llm()** (16 connections) — `Hephaestus/apps/api/app/routes/hephaestus.py`
- **ClaudeStream** (12 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **record()** (9 connections) — `Hephaestus/apps/api/app/services/ai_usage.py`
- **.open()** (8 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **go()** (4 connections) — `Hephaestus/apps/api/tests/test_claude_chat.py`
- **go()** (4 connections) — `Hephaestus/apps/api/tests/test_claude_chat.py`
- **test_a_refusal_is_said_not_left_empty()** (3 connections) — `Hephaestus/apps/api/tests/test_claude_chat.py`
- **test_stream_sends_openai_chunks_then_usage_and_done()** (3 connections) — `Hephaestus/apps/api/tests/test_claude_chat.py`
- **relay()** (2 connections) — `Hephaestus/apps/api/app/routes/hephaestus.py`
- **relay_claude()** (2 connections) — `Hephaestus/apps/api/app/routes/hephaestus.py`
- **Request** (1 connections)
- **Body {"payload": <chat-completions body>, "graph_id"?, "workspace_id"?}.…** (1 connections) — `Hephaestus/apps/api/app/routes/hephaestus.py`
- **Any** (1 connections)
- **None when streaming started; otherwise (status, error body) and everything is…** (1 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`
- **Opened before the HTTP response starts, so an error (bad key, rate limit) is…** (1 connections) — `Hephaestus/apps/api/app/services/claude_chat.py`

## Relationships

- [Claude Chat API](Claude_Chat_API.md) (8 shared connections)
- [Fake Claude Client](Fake_Claude_Client.md) (5 shared connections)
- [Hephaestus Graph Assistant](Hephaestus_Graph_Assistant.md) (4 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (3 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (3 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (2 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (1 shared connections)
- [Auth Routes](Auth_Routes.md) (1 shared connections)
- [Database Models](Database_Models.md) (1 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (1 shared connections)
- [Ontology Service](Ontology_Service.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/hephaestus.py`
- `Hephaestus/apps/api/app/services/ai_usage.py`
- `Hephaestus/apps/api/app/services/claude_chat.py`
- `Hephaestus/apps/api/tests/test_claude_chat.py`

## Audit Trail

- EXTRACTED: 43 (88%)
- INFERRED: 6 (12%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*