# Postgres Service Config

> 8 nodes · cohesion 0.25

## Key Concepts

- **postgres** (6 connections) — `Hephaestus/infra/docker-compose.yml`
- **environment** (4 connections) — `Hephaestus/infra/docker-compose.yml`
- **POSTGRES_DB** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **POSTGRES_PASSWORD** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **POSTGRES_USER** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **image** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **ports** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **volumes** (1 connections) — `Hephaestus/infra/docker-compose.yml`

## Relationships

- [Service Dependencies](Service_Dependencies.md) (1 shared connections)
- [Redis Service Config](Redis_Service_Config.md) (1 shared connections)

## Source Files

- `Hephaestus/infra/docker-compose.yml`

## Audit Trail

- EXTRACTED: 9 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*