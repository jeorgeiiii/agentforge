# Worker CI Job

> 8 nodes · cohesion 0.25

## Key Concepts

- **worker** (6 connections) — `Hephaestus/.github/workflows/ci.yml`
- **run** (5 connections) — `Hephaestus/.github/workflows/ci.yml`
- **defaults** (2 connections) — `Hephaestus/.github/workflows/ci.yml`
- **defaults** (2 connections) — `Hephaestus/.github/workflows/ci.yml`
- **working-directory** (1 connections) — `Hephaestus/.github/workflows/ci.yml`
- **name** (1 connections) — `Hephaestus/.github/workflows/ci.yml`
- **runs-on** (1 connections) — `Hephaestus/.github/workflows/ci.yml`
- **timeout-minutes** (1 connections) — `Hephaestus/.github/workflows/ci.yml`

## Relationships

- [CI Postgres Service](CI_Postgres_Service.md) (1 shared connections)
- [Core CI Job](Core_CI_Job.md) (1 shared connections)
- [Web CI Job](Web_CI_Job.md) (1 shared connections)
- [CI Pipeline Config](CI_Pipeline_Config.md) (1 shared connections)
- [CI Workflow Steps](CI_Workflow_Steps.md) (1 shared connections)

## Source Files

- `Hephaestus/.github/workflows/ci.yml`

## Audit Trail

- EXTRACTED: 12 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*