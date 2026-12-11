# Database Readiness Tests

> 3 nodes · cohesion 0.67

## Key Concepts

- **test_readiness_fails_when_database_is_down()** (4 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **__enter__()** (1 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **__exit__()** (1 connections) — `Hephaestus/apps/api/tests/test_production.py`

## Relationships

- [Production Settings Checks](Production_Settings_Checks.md) (1 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/test_production.py`

## Audit Trail

- EXTRACTED: 3 (75%)
- INFERRED: 1 (25%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*