# Route Security Tests

> 10 nodes · cohesion 0.31

## Key Concepts

- **test_route_security.py** (22 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **victim()** (7 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **test_outsiders_get_nothing_of_another_workspace()** (6 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **test_signed_out_requests_get_nothing()** (5 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **_fill()** (4 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **_routes()** (4 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **test_the_lists_only_name_routes_that_exist()** (2 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **value()** (1 connections) — `Hephaestus/apps/api/tests/test_route_security.py`
- **fixture** (1 connections)
- **Every API route is checked twice, so a new route without an access check fails…** (1 connections) — `Hephaestus/apps/api/tests/test_route_security.py`

## Relationships

- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (7 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (4 shared connections)
- [Core API Tests](Core_API_Tests.md) (4 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (2 shared connections)
- [Data Source Tests](Data_Source_Tests.md) (1 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (1 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)
- [Database Init & Seeding](Database_Init_&_Seeding.md) (1 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Database Models](Database_Models.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/test_route_security.py`

## Audit Trail

- EXTRACTED: 38 (97%)
- INFERRED: 1 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*