# Service Dependencies Config

> 12 nodes · cohesion 0.17

## Key Concepts

- **temporal** (6 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **depends_on** (4 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **postgres** (3 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **logging** (3 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **redis** (2 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **temporal** (2 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **depends_on** (2 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **condition** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **condition** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **condition** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **image** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **restart** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`

## Relationships

- [Docker Logging Configuration](Docker_Logging_Configuration.md) (3 shared connections)
- [Production Docker Compose](Production_Docker_Compose.md) (1 shared connections)
- [Postgres Environment Variables](Postgres_Environment_Variables.md) (1 shared connections)

## Source Files

- `Hephaestus/infra/docker-compose.prod.yml`

## Audit Trail

- EXTRACTED: 16 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*