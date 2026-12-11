# Migration Tests

> 13 nodes · cohesion 0.21

## Key Concepts

- **test_migrations.py** (17 connections) — `Hephaestus/apps/api/tests/test_migrations.py`
- **_engine()** (5 connections) — `Hephaestus/apps/api/tests/test_migrations.py`
- **app/__init__.py** (4 connections) — `Hephaestus/apps/api/app/__init__.py`
- **test_fresh_database_upgrade_matches_models_exactly()** (4 connections) — `Hephaestus/apps/api/tests/test_migrations.py`
- **test_real_pre_alembic_database_is_adopted_without_data_loss()** (4 connections) — `Hephaestus/apps/api/tests/test_migrations.py`
- **_diff()** (3 connections) — `Hephaestus/apps/api/tests/test_migrations.py`
- **test_downgrade_to_base_and_back()** (3 connections) — `Hephaestus/apps/api/tests/test_migrations.py`
- **alembic_autogenerate** (1 connections)
- **alembic_migration** (1 connections)
- **AgentForge API application.** (1 connections) — `Hephaestus/apps/api/app/__init__.py`
- **Path** (1 connections)
- **Cluster 20: Alembic migrations - fresh upgrade matches the models, downgrade…** (1 connections) — `Hephaestus/apps/api/tests/test_migrations.py`
- **skipif** (1 connections)

## Relationships

- [Database Init & Seeding](Database_Init_&_Seeding.md) (5 shared connections)
- [Database Models](Database_Models.md) (3 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (1 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [Row Level Security Migrations](Row_Level_Security_Migrations.md) (1 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)
- [Alembic Feature Migrations](Alembic_Feature_Migrations.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/__init__.py`
- `Hephaestus/apps/api/tests/test_migrations.py`

## Audit Trail

- EXTRACTED: 29 (97%)
- INFERRED: 1 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*