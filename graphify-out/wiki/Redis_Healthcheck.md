# Redis Healthcheck

> 12 nodes · cohesion 0.21

## Key Concepts

- **redis** (7 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **healthcheck** (5 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **healthcheck** (5 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **logging** (3 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **interval** (2 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **retries** (2 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **test** (2 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **timeout** (2 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **command** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **image** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **restart** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`
- **volumes** (1 connections) — `Hephaestus/infra/docker-compose.prod.yml`

## Relationships

- [Docker Logging Configuration](Docker_Logging_Configuration.md) (3 shared connections)
- [Production Docker Compose](Production_Docker_Compose.md) (1 shared connections)

## Source Files

- `Hephaestus/infra/docker-compose.prod.yml`

## Audit Trail

- EXTRACTED: 18 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*