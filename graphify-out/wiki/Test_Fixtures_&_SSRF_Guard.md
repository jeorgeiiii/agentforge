# Test Fixtures & SSRF Guard

> 44 nodes · cohesion 0.08

## Key Concepts

- **pytest** (115 connections)
- **test_fhir_private_hosts.py** (14 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **ssrf.py** (13 connections) — `Hephaestus/apps/worker/ssrf.py`
- **private_fhir_allowed()** (10 connections) — `Hephaestus/apps/worker/ssrf.py`
- **test_model_fallback.py** (10 connections) — `Hephaestus/apps/worker/tests/test_model_fallback.py`
- **resolve_llm_base_url()** (9 connections) — `Hephaestus/apps/worker/activities.py`
- **fhir_url_check()** (9 connections) — `Hephaestus/apps/worker/ssrf.py`
- **api/tests/conftest.py** (8 connections) — `Hephaestus/apps/api/tests/conftest.py`
- **refuse_dev_settings_in_production()** (7 connections) — `Hephaestus/apps/worker/ssrf.py`
- **asyncio** (7 connections)
- **test_fhir_client_never_downgrades_https_to_http()** (7 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **test_private_fhir_allowed_in_development_only()** (7 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **_setup()** (7 connections) — `Hephaestus/apps/worker/tests/test_model_fallback.py`
- **test_private_fhir_refused_by_default()** (6 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **test_llm_base_url.py** (6 connections) — `Hephaestus/apps/worker/tests/test_llm_base_url.py`
- **test_fhir_client_reads_plain_http_only_when_allowed()** (5 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **_dev_flag()** (4 connections) — `Hephaestus/apps/worker/ssrf.py`
- **test_dev_switch_reaches_only_this_machine_or_listed_hosts()** (4 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **test_http_block_still_refuses_private_hosts()** (4 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **test_private_fhir_still_refuses_credentials_and_odd_schemes()** (4 connections) — `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- **test_block_url_only_for_known_model_hosts()** (3 connections) — `Hephaestus/apps/worker/tests/test_llm_base_url.py`
- **test_key_base_url_wins_and_block_cannot_redirect()** (3 connections) — `Hephaestus/apps/worker/tests/test_llm_base_url.py`
- **test_a_per_minute_limit_waits_instead_of_switching()** (3 connections) — `Hephaestus/apps/worker/tests/test_model_fallback.py`
- **test_daily_limit_moves_to_the_next_model()** (3 connections) — `Hephaestus/apps/worker/tests/test_model_fallback.py`
- **test_no_fallbacks_listed_behaves_as_before()** (3 connections) — `Hephaestus/apps/worker/tests/test_model_fallback.py`
- *... and 19 more nodes in this community*

## Relationships

- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (22 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (18 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (8 shared connections)
- [FHIR Configuration & Resources](FHIR_Configuration_&_Resources.md) (6 shared connections)
- [Object Count Requests](Object_Count_Requests.md) (6 shared connections)
- [Object Request Tests](Object_Request_Tests.md) (6 shared connections)
- [Integrations Catalog](Integrations_Catalog.md) (6 shared connections)
- [Physician App Definition](Physician_App_Definition.md) (5 shared connections)
- [Ontology Core Model](Ontology_Core_Model.md) (5 shared connections)
- [Scheduling & Booking Blocks](Scheduling_&_Booking_Blocks.md) (4 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (3 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/conftest.py`
- `Hephaestus/apps/worker/activities.py`
- `Hephaestus/apps/worker/ssrf.py`
- `Hephaestus/apps/worker/tests/test_fhir_private_hosts.py`
- `Hephaestus/apps/worker/tests/test_llm_base_url.py`
- `Hephaestus/apps/worker/tests/test_model_fallback.py`

## Audit Trail

- EXTRACTED: 213 (97%)
- INFERRED: 7 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*