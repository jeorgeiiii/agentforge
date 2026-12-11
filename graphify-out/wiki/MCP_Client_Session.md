# MCP Client Session

> 25 nodes · cohesion 0.15

## Key Concepts

- **McpSession** (19 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **worker/tests/test_mcp.py** (14 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **._send()** (9 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **_parse()** (6 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **.call_tool()** (5 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **.list_tools()** (5 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **Any** (5 connections)
- **fake_server()** (5 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **test_list_and_call_over_json_and_sse()** (5 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **test_server_errors_are_clear()** (5 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **go()** (4 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **test_the_agent_gets_only_read_only_tools()** (4 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **.__aenter__()** (3 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **go()** (3 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **test_unapproved_or_plain_http_servers_are_refused()** (3 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **.__aexit__()** (2 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **._headers()** (2 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **approved()** (2 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **Response** (1 connections)
- **One short session: open, use, close (nothing stays open between agent steps).** (1 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **handler()** (1 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **fixture** (1 connections)
- **MCP connectors (gap 8b) against a fake MCP server: JSON and SSE answers,…** (1 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **credential()** (1 connections) — `Hephaestus/apps/worker/tests/test_mcp.py`
- **parametrize** (1 connections)

## Relationships

- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (12 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (3 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)
- [FHIR Client](FHIR_Client.md) (1 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/mcp_client.py`
- `Hephaestus/apps/worker/tests/test_mcp.py`

## Audit Trail

- EXTRACTED: 55 (86%)
- INFERRED: 9 (14%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*