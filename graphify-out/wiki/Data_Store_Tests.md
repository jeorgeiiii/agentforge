# Data Store Tests

> 41 nodes · cohesion 0.11

## Key Concepts

- **test_data_stores.py** (71 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **provision_postgres()** (25 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **_owner()** (17 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **_team()** (14 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **_create()** (12 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **_duck_with_table()** (9 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_delete_needs_the_name_then_purge_removes_the_file()** (9 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_deleted_postgres_store_cannot_log_in_and_is_purged()** (9 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_a_failing_store_purge_does_not_stop_retention()** (8 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **pg_stores()** (7 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_provisioned_postgres_store_reads_its_own_tables()** (7 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_store_roles_cannot_reach_other_data()** (7 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **drop_postgres_store()** (6 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **pg_admin_url()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_create_and_import_through_the_api()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_dropping_a_store_with_tables_leaves_nothing()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_failed_provisioning_leaves_nothing_behind()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_store_roles_get_permission_denied_on_real_tables()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_workspace_purge_removes_its_stores()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **_upload()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **_write()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_duckdb_sql_cannot_reach_files_or_network()** (5 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_only_owners_create_import_and_delete()** (5 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_only_owners_provision()** (5 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **test_postgres_import_is_not_cut_off_by_the_query_timeout()** (5 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- *... and 16 more nodes in this community*

## Relationships

- [Company Database Connections](Company_Database_Connections.md) (22 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (17 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (14 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (9 shared connections)
- [Store File Imports](Store_File_Imports.md) (8 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (7 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (6 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (6 shared connections)
- [Object Count Requests](Object_Count_Requests.md) (5 shared connections)
- [Core API Tests](Core_API_Tests.md) (5 shared connections)
- [Ontology Action Tests](Ontology_Action_Tests.md) (4 shared connections)
- [Object Request Tests](Object_Request_Tests.md) (4 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/data_stores.py`
- `Hephaestus/apps/api/tests/test_data_stores.py`

## Audit Trail

- EXTRACTED: 210 (94%)
- INFERRED: 13 (6%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*