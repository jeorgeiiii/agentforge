# Unexpected Error Handling

> 6 nodes · cohesion 0.33

## Key Concepts

- **test_unexpected_errors.py** (6 connections) — `Hephaestus/apps/api/tests/test_unexpected_errors.py`
- **fastapi_testclient** (5 connections)
- **routes/__init__.py** (2 connections) — `Hephaestus/apps/api/app/routes/__init__.py`
- **test_unexpected_error_returns_json_with_request_id()** (2 connections) — `Hephaestus/apps/api/tests/test_unexpected_errors.py`
- **An unexpected crash answers JSON with a request id (the UI shows it), never a…** (1 connections) — `Hephaestus/apps/api/tests/test_unexpected_errors.py`
- **boom()** (1 connections) — `Hephaestus/apps/api/tests/test_unexpected_errors.py`

## Relationships

- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (2 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [Physician App Definition](Physician_App_Definition.md) (1 shared connections)
- [Auth Routes](Auth_Routes.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/__init__.py`
- `Hephaestus/apps/api/tests/test_unexpected_errors.py`

## Audit Trail

- EXTRACTED: 11 (92%)
- INFERRED: 1 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*