# Env File Loading

> 9 nodes · cohesion 0.25

## Key Concepts

- **env_paths()** (6 connections) — `Hephaestus/apps/worker/main.py`
- **test_env_files.py** (5 connections) — `Hephaestus/apps/worker/tests/test_env_files.py`
- **_load_env_files()** (3 connections) — `Hephaestus/apps/worker/main.py`
- **test_env_paths_in_a_shallow_container_folder()** (2 connections) — `Hephaestus/apps/worker/tests/test_env_files.py`
- **test_env_paths_in_the_repo()** (2 connections) — `Hephaestus/apps/worker/tests/test_env_files.py`
- **Path** (1 connections)
- **Local runs: read KEY=VALUE lines from the repo-root .env, then apps/worker/.env…** (1 connections) — `Hephaestus/apps/worker/main.py`
- **The repo-root .env (two levels up) when there is one, then this folder's .env…** (1 connections) — `Hephaestus/apps/worker/main.py`
- **The worker image runs from /app; finding .env files must not look above the…** (1 connections) — `Hephaestus/apps/worker/tests/test_env_files.py`

## Relationships

- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (3 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/worker/main.py`
- `Hephaestus/apps/worker/tests/test_env_files.py`

## Audit Trail

- EXTRACTED: 13 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*