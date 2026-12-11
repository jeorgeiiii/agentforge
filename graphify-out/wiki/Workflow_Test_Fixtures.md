# Workflow Test Fixtures

> 11 nodes · cohesion 0.16

## Key Concepts

- **api()** (6 connections) — `Hephaestus/apps/worker/tests/test_events.py`
- **fake_ai()** (5 connections) — `Hephaestus/apps/worker/tests/test_classify_node.py`
- **fake_api()** (1 connections) — `Hephaestus/apps/worker/tests/test_classify_node.py`
- **handler()** (1 connections) — `Hephaestus/apps/worker/tests/test_classify_node.py`
- **public_ok()** (1 connections) — `Hephaestus/apps/worker/tests/test_classify_node.py`
- **fixture** (1 connections)
- **fake_api()** (1 connections) — `Hephaestus/apps/worker/tests/test_events.py`
- **model()** (1 connections) — `Hephaestus/apps/worker/tests/test_events.py`
- **public_ok()** (1 connections) — `Hephaestus/apps/worker/tests/test_events.py`
- **fixture** (1 connections)
- **Captures every checkpoint the workflow sends (state + events).** (1 connections) — `Hephaestus/apps/worker/tests/test_events.py`

## Relationships

- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/tests/test_classify_node.py`
- `Hephaestus/apps/worker/tests/test_events.py`

## Audit Trail

- EXTRACTED: 5 (45%)
- INFERRED: 6 (55%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*