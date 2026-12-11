# Managed Data Stores

> 51 nodes · cohesion 0.07

## Key Concepts

- **data_stores.py** (56 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **store_import.py** (43 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **import_file()** (24 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **open_duckdb()** (23 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **provision_duckdb()** (19 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **tempfile** (15 connections)
- **threading** (13 connections)
- **stage_file()** (10 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **clean_identifier()** (8 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **_into_postgres()** (8 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **_into_duckdb()** (7 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **Staged** (7 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **contextlib** (6 connections)
- **_admin_engine()** (6 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **_one_import_at_a_time()** (6 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **_xlsx_to_csv()** (6 connections) — `Hephaestus/apps/api/app/services/store_import.py`
- **test_concurrent_imports_into_one_duckdb_store_keep_both_tables()** (6 connections) — `Hephaestus/apps/api/tests/test_data_stores.py`
- **shutil** (6 connections)
- **collections_abc** (5 connections)
- **_admin_url()** (5 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **capabilities()** (5 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **create_store()** (5 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **lock_duckdb()** (5 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **Session** (5 connections)
- **sqlalchemy_engine** (5 connections)
- *... and 26 more nodes in this community*

## Relationships

- [Company Database Connections](Company_Database_Connections.md) (34 shared connections)
- [Data Store Tests](Data_Store_Tests.md) (17 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (12 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (10 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (7 shared connections)
- [App Chart Tests](App_Chart_Tests.md) (7 shared connections)
- [HelixDB Graph Sync Tests](HelixDB_Graph_Sync_Tests.md) (6 shared connections)
- [Data Source Tests](Data_Source_Tests.md) (6 shared connections)
- [SSH Tunnels](SSH_Tunnels.md) (5 shared connections)
- [Store File Imports](Store_File_Imports.md) (5 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (4 shared connections)
- [Tasks & Follow-ups](Tasks_&_Follow-ups.md) (4 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/data_stores.py`
- `Hephaestus/apps/api/app/services/store_import.py`
- `Hephaestus/apps/api/tests/test_data_stores.py`
- `Hephaestus/apps/api/tests/test_store_import.py`

## Audit Trail

- EXTRACTED: 258 (97%)
- INFERRED: 7 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*