# FHIR Configuration & Resources

> 53 nodes · cohesion 0.09

## Key Concepts

- **fhir.py** (40 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **test_fhir.py** (23 connections) — `Hephaestus/apps/core/tests/test_fhir.py`
- **Any** (17 connections)
- **_concept()** (12 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_ref()** (11 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_first()** (10 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **flatten()** (10 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **validate_fhir_config()** (9 connections) — `Hephaestus/apps/core/agentforge_core/builtin_nodes.py`
- **check_server_settings()** (9 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **check_params()** (8 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **check_id()** (7 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **check_resource_type()** (7 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_observation()** (7 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **bundle_resources()** (6 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **outcome_message()** (6 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_encounter()** (5 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_name()** (5 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **next_link()** (5 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_range_check()** (5 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **test_inputs_are_checked_before_anything_is_sent()** (5 connections) — `Hephaestus/apps/core/tests/test_fhir.py`
- **_validate_dev_fhir_url()** (5 connections) — `Hephaestus/apps/worker/ssrf.py`
- **_actor()** (4 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_appointment()** (4 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **dev_host_allowed()** (4 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- **_generic()** (4 connections) — `Hephaestus/apps/core/agentforge_core/fhir.py`
- *... and 28 more nodes in this community*

## Relationships

- [Built-in Node Specs](Built-in_Node_Specs.md) (13 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (6 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (6 shared connections)
- [FHIR Client](FHIR_Client.md) (4 shared connections)
- [Column Masking](Column_Masking.md) (3 shared connections)
- [Scheduling & Booking Blocks](Scheduling_&_Booking_Blocks.md) (1 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (1 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (1 shared connections)
- [Sensitive Data Guard](Sensitive_Data_Guard.md) (1 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/core/agentforge_core/builtin_nodes.py`
- `Hephaestus/apps/core/agentforge_core/fhir.py`
- `Hephaestus/apps/core/tests/test_fhir.py`
- `Hephaestus/apps/worker/ssrf.py`

## Audit Trail

- EXTRACTED: 143 (86%)
- INFERRED: 23 (14%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*