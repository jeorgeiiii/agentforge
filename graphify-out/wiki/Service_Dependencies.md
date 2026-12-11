# Service Dependencies

> 14 nodes · cohesion 0.15

## Key Concepts

- **services** (9 connections) — `Hephaestus/infra/docker-compose.yml`
- **api** (5 connections) — `Hephaestus/infra/docker-compose.yml`
- **temporal** (4 connections) — `Hephaestus/infra/docker-compose.yml`
- **worker** (4 connections) — `Hephaestus/infra/docker-compose.yml`
- **depends_on** (3 connections) — `Hephaestus/infra/docker-compose.yml`
- **temporal** (3 connections) — `Hephaestus/infra/docker-compose.yml`
- **depends_on** (3 connections) — `Hephaestus/infra/docker-compose.yml`
- **postgres** (2 connections) — `Hephaestus/infra/docker-compose.yml`
- **ports** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **condition** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **command** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **condition** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **image** (1 connections) — `Hephaestus/infra/docker-compose.yml`
- **ports** (1 connections) — `Hephaestus/infra/docker-compose.yml`

## Relationships

- [Web Service Config](Web_Service_Config.md) (2 shared connections)
- [Docker Build Args](Docker_Build_Args.md) (2 shared connections)
- [Docker Volumes](Docker_Volumes.md) (1 shared connections)
- [Postgres Service Config](Postgres_Service_Config.md) (1 shared connections)
- [Redis Service Config](Redis_Service_Config.md) (1 shared connections)
- [Mailpit Docker Service](Mailpit_Docker_Service.md) (1 shared connections)
- [HelixDB Service Config](HelixDB_Service_Config.md) (1 shared connections)
- [Deployment Environment Variables](Deployment_Environment_Variables.md) (1 shared connections)
- [Worker Environment Variables](Worker_Environment_Variables.md) (1 shared connections)

## Source Files

- `Hephaestus/infra/docker-compose.yml`

## Audit Trail

- EXTRACTED: 25 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*