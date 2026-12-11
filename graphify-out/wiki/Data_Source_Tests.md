# Data Source Tests

> 33 nodes · cohesion 0.14

## Key Concepts

- **test_data_sources.py** (36 connections) — `Hephaestus/apps/api/tests/test_data_sources.py`
- **api/tests/test_ontology.py** (35 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **_owner_with_source()** (20 connections) — `Hephaestus/apps/api/tests/test_data_sources.py`
- **_team()** (13 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **_get()** (10 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **_save()** (10 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **_map_customer()** (8 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_draft_then_publish_writes_the_dictionary()** (8 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **_publish()** (7 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_publish_refuses_another_workspaces_database()** (7 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_rollback_makes_a_new_version_and_rewrites_the_dictionary()** (7 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **_store_with_referrals()** (6 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_a_dictionary_save_cannot_change_ontology_concepts()** (6 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_a_draft_action_on_an_unmapped_property_still_loads()** (6 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_okf_export_one_page_per_type_without_connection_details()** (6 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_publishing_actions_on_a_store_makes_their_columns_writable()** (6 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **sqlite3** (6 connections)
- **test_deleted_store_is_not_found()** (5 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **published()** (5 connections) — `Hephaestus/apps/api/tests/test_objects.py`
- **test_a_stale_save_is_refused()** (5 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_actions_on_a_company_database_without_a_write_login_warn()** (5 connections) — `Hephaestus/apps/api/tests/test_ontology.py`
- **test_company_databases_must_use_tls()** (4 connections) — `Hephaestus/apps/api/tests/test_data_sources.py`
- **test_connect_lists_tables_and_hides_the_address()** (4 connections) — `Hephaestus/apps/api/tests/test_data_sources.py`
- **test_a_workflow_whose_agent_could_write_sql_cannot_be_saved()** (3 connections) — `Hephaestus/apps/api/tests/test_data_sources.py`
- **test_only_owners_connect_and_bad_addresses_are_explained()** (3 connections) — `Hephaestus/apps/api/tests/test_data_sources.py`
- *... and 8 more nodes in this community*

## Relationships

- [Account Management Tests](Account_Management_Tests.md) (20 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (11 shared connections)
- [Core API Tests](Core_API_Tests.md) (9 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (7 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (6 shared connections)
- [Object Request Tests](Object_Request_Tests.md) (5 shared connections)
- [Store File Imports](Store_File_Imports.md) (5 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (4 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (4 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (4 shared connections)
- [Ontology Service](Ontology_Service.md) (4 shared connections)
- [Data Store Tests](Data_Store_Tests.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/test_data_sources.py`
- `Hephaestus/apps/api/tests/test_data_stores.py`
- `Hephaestus/apps/api/tests/test_objects.py`
- `Hephaestus/apps/api/tests/test_ontology.py`

## Audit Trail

- EXTRACTED: 163 (94%)
- INFERRED: 10 (6%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*