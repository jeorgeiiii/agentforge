# App Block Validation

> 18 nodes · cohesion 0.19

## Key Concepts

- **app_blocks.py** (21 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **validate_definition()** (10 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **Any** (7 connections)
- **check_read_only_sql()** (7 connections) — `Hephaestus/apps/api/app/services/data_sources.py`
- **check_query()** (6 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **agent_refs()** (5 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **check_slug()** (5 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **command_center_definition()** (5 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **_fail()** (5 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **default_definition()** (4 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **block_types()** (3 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **_schema()** (2 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **BlockType** (1 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **Block types for the App builder (PRD A-02) and validation of an app definition.…** (1 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **(block, config key, agent id) for every agent a definition uses.** (1 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **A general Command center - for a physician, a CFO, a sales lead ...: today's…** (1 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **Raise a 422 naming the first problem, or return the definition unchanged.…** (1 connections) — `Hephaestus/apps/api/app/services/app_blocks.py`
- **One read-only statement, or a clear error. (The read-only connection is the…** (1 connections) — `Hephaestus/apps/api/app/services/data_sources.py`

## Relationships

- [Apps Service](Apps_Service.md) (11 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (3 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (3 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (2 shared connections)
- [App Routes](App_Routes.md) (2 shared connections)
- [Config Validators](Config_Validators.md) (2 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (1 shared connections)
- [App Data Validation](App_Data_Validation.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/app_blocks.py`
- `Hephaestus/apps/api/app/services/data_sources.py`

## Audit Trail

- EXTRACTED: 55 (96%)
- INFERRED: 2 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*