# Fake Model Fixtures

> 6 nodes · cohesion 0.33

## Key Concepts

- **world()** (6 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- **fixture** (1 connections)
- **Fake model (echoes how many messages it saw) + fake API memory store.** (1 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- **fake_api()** (1 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- **model()** (1 connections) — `Hephaestus/apps/worker/tests/test_memory.py`
- **public_ok()** (1 connections) — `Hephaestus/apps/worker/tests/test_memory.py`

## Relationships

- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/tests/test_memory.py`

## Audit Trail

- EXTRACTED: 3 (50%)
- INFERRED: 3 (50%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*