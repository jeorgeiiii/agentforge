# Fake Temporal Client

> 12 nodes · cohesion 0.18

## Key Concepts

- **FakeTemporal** (8 connections) — `Hephaestus/demo/tests/run_env.py`
- **_Handle** (6 connections) — `Hephaestus/demo/tests/run_env.py`
- **.get_schedule_handle()** (2 connections) — `Hephaestus/demo/tests/run_env.py`
- **.get_workflow_handle()** (2 connections) — `Hephaestus/demo/tests/run_env.py`
- **.__getattr__()** (2 connections) — `Hephaestus/demo/tests/run_env.py`
- **.create_schedule()** (1 connections) — `Hephaestus/demo/tests/run_env.py`
- **.__init__()** (1 connections) — `Hephaestus/demo/tests/run_env.py`
- **.start_workflow()** (1 connections) — `Hephaestus/demo/tests/run_env.py`
- **noop()** (1 connections) — `Hephaestus/demo/tests/run_env.py`
- **.__init__()** (1 connections) — `Hephaestus/demo/tests/run_env.py`
- **.signal()** (1 connections) — `Hephaestus/demo/tests/run_env.py`
- **What the API would send to Temporal: start requests are kept for the test to…** (1 connections) — `Hephaestus/demo/tests/run_env.py`

## Relationships

- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (3 shared connections)

## Source Files

- `Hephaestus/demo/tests/run_env.py`

## Audit Trail

- EXTRACTED: 14 (93%)
- INFERRED: 1 (7%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*