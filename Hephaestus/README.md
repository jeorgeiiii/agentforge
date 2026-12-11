# AgentForge

Aavya's agent platform: people build agents and workflows on a visual canvas, connect them to company data and
systems under strict controls, and run them durably with human approvals, audit and cost tracking.

**Read first:** `SECURITY_NOTICE.md` (secrets to rotate), `docs/MODULES.md` (the 13 modules and build order),
`docs/USECASE_MEDICAL.md` (first use case), `docs/EDITIONS.md` (products, editions, super admin).

## Stack

- `apps/web`: Next.js 15, React 19, React Flow editor
- `apps/api`: FastAPI, SQLAlchemy, Alembic (Postgres; SQLite for tests)
- `apps/worker`: Temporal worker that runs graphs and agents
- `apps/core`: shared, dependency-free logic (node registry, compiler, expressions, masking, FHIR, consent)
- `infra`: Docker Compose for local and single-server production
- `tests`: synthetic demo databases (clinic, finance, Nimbus) with answer keys

## Run locally

```bash
cp .env.example .env          # fill in your own keys
docker compose -f infra/docker-compose.yml up --build
```

Web: http://localhost:3000 · API docs: http://localhost:8000/docs · Temporal UI: http://localhost:8233

## Tests

```bash
cd apps/core   && python -m pytest -q
cd apps/api    && python -m pytest -q
cd apps/worker && python -m pytest -q   # needs to download the Temporal test server once
```
