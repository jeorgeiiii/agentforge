# Sensitive Data Guard

> 46 nodes · cohesion 0.10

## Key Concepts

- **test_sensitive_data.py** (39 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **sensitive.py** (26 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **check_sensitive_data()** (25 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **_setup()** (17 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **credential_has_agreement()** (12 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **_synthetic_ehr()** (12 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **_sensitive_object_types()** (11 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **is_private_model()** (10 connections) — `Hephaestus/apps/core/agentforge_core/model_hosts.py`
- **test_a_key_for_an_approved_private_model_counts_as_covered()** (9 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **source_is_sensitive()** (7 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **_ir()** (7 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **test_a_synthetic_ehr_key_counts_only_in_local_development()** (7 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **test_the_synthetic_mark_counts_only_for_local_demo_hosts()** (7 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **model_hosts.py** (7 connections) — `Hephaestus/apps/core/agentforge_core/model_hosts.py`
- **_walk()** (6 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **Any** (5 connections)
- **_fhir_key()** (5 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **test_a_database_that_masks_columns_is_sensitive_by_default()** (5 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **test_business_objects_with_private_properties_follow_the_database_mark()** (5 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **_as_id()** (4 connections) — `Hephaestus/apps/api/app/services/sensitive.py`
- **Session** (4 connections)
- **test_ordinary_data_is_unaffected()** (4 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **test_outside_reads_are_written_to_the_audit_log()** (4 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **test_sensitive_workflow_with_a_covered_key_runs()** (4 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- **test_sensitive_workflow_with_an_uncovered_ai_key_is_refused()** (4 connections) — `Hephaestus/apps/api/tests/test_sensitive_data.py`
- *... and 21 more nodes in this community*

## Relationships

- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (14 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (12 shared connections)
- [Ontology Service](Ontology_Service.md) (11 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (10 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (7 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (4 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (4 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (3 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (3 shared connections)
- [Knowledge Base Service](Knowledge_Base_Service.md) (2 shared connections)
- [Database Models](Database_Models.md) (2 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/sensitive.py`
- `Hephaestus/apps/api/tests/test_sensitive_data.py`
- `Hephaestus/apps/core/agentforge_core/model_hosts.py`
- `Hephaestus/apps/core/tests/test_model_hosts.py`

## Audit Trail

- EXTRACTED: 168 (92%)
- INFERRED: 14 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*