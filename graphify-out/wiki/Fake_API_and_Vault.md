# Fake API and Vault

> 6 nodes · cohesion 0.33

## Key Concepts

- **service()** (6 connections) — `Hephaestus/apps/worker/tests/test_connectors.py`
- **fixture** (1 connections)
- **Fake third-party API + fake vault. `state["reply"]` = (status, json) the…** (1 connections) — `Hephaestus/apps/worker/tests/test_connectors.py`
- **fake_vault()** (1 connections) — `Hephaestus/apps/worker/tests/test_connectors.py`
- **handler()** (1 connections) — `Hephaestus/apps/worker/tests/test_connectors.py`
- **public_ok()** (1 connections) — `Hephaestus/apps/worker/tests/test_connectors.py`

## Relationships

- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/tests/test_connectors.py`

## Audit Trail

- EXTRACTED: 3 (50%)
- INFERRED: 3 (50%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*