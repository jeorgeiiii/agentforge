# Redis Service Config

> 10 nodes · cohesion 0.27

## Key Concepts

- **healthcheck** (5 connections) — `Hephaestus/infra/docker-compose.yml`
- **healthcheck** (5 connections) — `Hephaestus/infra/docker-compose.yml`
- **redis** (5 connections) — `Hephaestus/infra/docker-compose.yml`
- **interval** (2 connections) — `Hephaestus/infra/docker-compose.yml`
- **retries** (2 connections) — `Hephaestus/infra/docker-compose.yml`
- **test** (2 connections) — `Hephaestus/infra/docker-compose.yml`
- **timeout** (2 connections) — `Hephaestus/infra/docker-compose.yml`
- **image** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **ports** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **volumes** (1 connections) — `Hephaestus/infra/docker-compose.yml`

## Relationships

- [Postgres Service Config](Postgres_Service_Config.md) (1 shared connections)
- [Service Dependencies](Service_Dependencies.md) (1 shared connections)

## Source Files

- `Hephaestus/infra/docker-compose.yml`

## Audit Trail

- EXTRACTED: 14 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*