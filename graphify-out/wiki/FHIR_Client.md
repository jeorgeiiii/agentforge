# FHIR Client

> 39 nodes · cohesion 0.10

## Key Concepts

- **test_fhir_node.py** (24 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **fhir_client.py** (17 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **_run()** (9 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **._get()** (8 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **.search()** (8 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **FhirClient** (7 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **FhirError** (7 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **Any** (7 connections)
- **client_assertion()** (6 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **_headers()** (6 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **_token()** (6 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **.read()** (5 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **server()** (5 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **._client()** (4 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **AsyncClient** (4 connections)
- **bundle()** (4 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **observation()** (4 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **test_a_next_page_on_another_server_is_refused()** (4 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **test_search_signs_in_pages_and_flattens()** (4 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **.__init__()** (3 connections) — `Hephaestus/apps/worker/fhir_client.py`
- **handler()** (3 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- **jwt** (3 connections)
- **AsyncBaseTransport** (2 connections)
- **.__init__()** (2 connections) — `Hephaestus/apps/worker/mcp_client.py`
- **test_bearer_token_servers_work_too()** (2 connections) — `Hephaestus/apps/worker/tests/test_fhir_node.py`
- *... and 14 more nodes in this community*

## Relationships

- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (6 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (6 shared connections)
- [FHIR Configuration & Resources](FHIR_Configuration_&_Resources.md) (4 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (3 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (2 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [MCP Client Session](MCP_Client_Session.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/fhir_client.py`
- `Hephaestus/apps/worker/mcp_client.py`
- `Hephaestus/apps/worker/tests/test_fhir_node.py`

## Audit Trail

- EXTRACTED: 95 (95%)
- INFERRED: 5 (5%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*