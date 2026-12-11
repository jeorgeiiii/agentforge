# Company Database Connections

> 80 nodes · cohesion 0.07

## Key Concepts

- **DataSourceRecord** (113 connections) — `Hephaestus/apps/api/app/models.py`
- **services/data_sources.py** (100 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **decrypt_value()** (40 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **run_query()** (31 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **update_source()** (25 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **Any** (22 connections)
- **services/discovery.py** (21 connections) — `Hephaestus/apps/api/app/services/discovery.py`
- **discover()** (21 connections) — `Hephaestus/apps/api/app/services/discovery.py`
- **_check_host()** (17 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **refresh_schema()** (17 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **source_to_dict()** (17 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **create_source()** (16 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **_parse()** (16 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **ssh_of()** (15 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **connected_engine()** (14 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **_friendly_error()** (14 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **_current_values()** (14 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **set_write_url()** (14 connections) — `Hephaestus/apps/api/app/services/data_writes.py`
- **validate_dictionary()** (12 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **Session** (11 connections)
- **delete_store()** (11 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **sqlalchemy_exc** (11 connections)
- **check_source_for_run()** (10 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **duckdb_select()** (10 connections) — `Hephaestus/apps/api/app/services/data_stores.py`
- **_check_tls()** (9 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- *... and 55 more nodes in this community*

## Relationships

- [Managed Data Stores](Managed_Data_Stores.md) (34 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (30 shared connections)
- [Record Write Planning](Record_Write_Planning.md) (29 shared connections)
- [Ontology Service](Ontology_Service.md) (27 shared connections)
- [Data Store Tests](Data_Store_Tests.md) (22 shared connections)
- [Data Source Routes](Data_Source_Routes.md) (21 shared connections)
- [SSH Tunnels](SSH_Tunnels.md) (17 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (16 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (14 shared connections)
- [Sensitive Data Guard](Sensitive_Data_Guard.md) (12 shared connections)
- [Data Source Tests](Data_Source_Tests.md) (11 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (11 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/services/credentials.py`
- `Hephaestus/apps/api/app/services/data_sources.py`
- `Hephaestus/apps/api/app/services/data_stores.py`
- `Hephaestus/apps/api/app/services/data_writes.py`
- `Hephaestus/apps/api/app/services/discovery.py`
- `Hephaestus/apps/api/app/services/tunnels.py`
- `Hephaestus/apps/api/tests/test_data_sources.py`
- `Hephaestus/apps/api/tests/test_data_stores.py`

## Audit Trail

- EXTRACTED: 494 (85%)
- INFERRED: 86 (15%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*