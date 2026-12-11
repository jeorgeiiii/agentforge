# Request Context & Error Handlers

> 51 nodes · cohesion 0.05

## Key Concepts

- **utils.py** (28 connections) — `Hephaestus/apps/api/app/utils.py`
- **test_utils.py** (19 connections) — `Hephaestus/apps/api/tests/test_utils.py`
- **paginate()** (9 connections) — `Hephaestus/apps/api/app/utils.py`
- **JsonFormatter** (8 connections) — `Hephaestus/apps/api/app/utils.py`
- **request_context()** (7 connections) — `Hephaestus/apps/api/app/main.py`
- **integrity_error_handler()** (6 connections) — `Hephaestus/apps/api/app/main.py`
- **operational_error_handler()** (6 connections) — `Hephaestus/apps/api/app/main.py`
- **log_structured_event()** (6 connections) — `Hephaestus/apps/api/app/utils.py`
- **with_transaction()** (6 connections) — `Hephaestus/apps/api/app/utils.py`
- **Request** (5 connections)
- **service_error_handler()** (5 connections) — `Hephaestus/apps/api/app/main.py`
- **configure_logging()** (5 connections) — `Hephaestus/apps/api/app/utils.py`
- **Timer** (5 connections) — `Hephaestus/apps/api/app/utils.py`
- **accept_request_id()** (4 connections) — `Hephaestus/apps/api/app/utils.py`
- **test_json_formatter_includes_request_id_and_exceptions()** (4 connections) — `Hephaestus/apps/api/tests/test_utils.py`
- **test_paginate_walks_all_rows_once()** (4 connections) — `Hephaestus/apps/api/tests/test_utils.py`
- **exception_handler** (3 connections)
- **_RequestIdFilter** (3 connections) — `Hephaestus/apps/api/app/utils.py`
- **test_access_log_line_has_structured_fields()** (3 connections) — `Hephaestus/apps/api/tests/test_utils.py`
- **test_database_errors_become_clear_http_errors()** (3 connections) — `Hephaestus/apps/api/tests/test_utils.py`
- **test_with_transaction_rolls_back_everything_on_error()** (3 connections) — `Hephaestus/apps/api/tests/test_utils.py`
- **JSONResponse** (3 connections)
- **get_current_timestamp()** (2 connections) — `Hephaestus/apps/api/app/utils.py`
- **.format()** (2 connections) — `Hephaestus/apps/api/app/utils.py`
- **datetime** (2 connections)
- *... and 26 more nodes in this community*

## Relationships

- [API Auth Dependencies](API_Auth_Dependencies.md) (14 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (6 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (4 shared connections)
- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (3 shared connections)
- [Product Modules Admin](Product_Modules_Admin.md) (2 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (2 shared connections)
- [Observability & Tracing](Observability_&_Tracing.md) (2 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (1 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (1 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (1 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/main.py`
- `Hephaestus/apps/api/app/utils.py`
- `Hephaestus/apps/api/tests/test_utils.py`

## Audit Trail

- EXTRACTED: 109 (97%)
- INFERRED: 3 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*