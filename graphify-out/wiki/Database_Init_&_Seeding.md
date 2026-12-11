# Database Init & Seeding

> 26 nodes · cohesion 0.12

## Key Concepts

- **db.py** (60 connections) — `Hephaestus/apps/api/app/db.py`
- **seed_test_accounts.py** (20 connections) — `Hephaestus/apps/api/app/seed_test_accounts.py`
- **seed()** (14 connections) — `Hephaestus/apps/api/app/seed_test_accounts.py`
- **test_command_center.py** (13 connections) — `Hephaestus/apps/api/tests/test_command_center.py`
- **initialize_database()** (11 connections) — `Hephaestus/apps/api/app/db.py`
- **test_seed_test_accounts.py** (10 connections) — `Hephaestus/apps/api/tests/test_seed_test_accounts.py`
- **_setup()** (6 connections) — `Hephaestus/apps/api/tests/test_command_center.py`
- **main()** (5 connections) — `Hephaestus/apps/api/app/seed_test_accounts.py`
- **test_approvals_and_latest_result_show_real_data()** (5 connections) — `Hephaestus/apps/api/tests/test_command_center.py`
- **test_other_workspaces_never_see_my_approvals()** (5 connections) — `Hephaestus/apps/api/tests/test_command_center.py`
- **_adopt_legacy_columns()** (4 connections) — `Hephaestus/apps/api/app/db.py`
- **_alembic_config()** (4 connections) — `Hephaestus/apps/api/app/db.py`
- **_blocks()** (4 connections) — `Hephaestus/apps/api/tests/test_command_center.py`
- **test_the_template_builds_a_general_command_center()** (4 connections) — `Hephaestus/apps/api/tests/test_command_center.py`
- **_make_engine()** (3 connections) — `Hephaestus/apps/api/app/db.py`
- **plus_address()** (3 connections) — `Hephaestus/apps/api/app/seed_test_accounts.py`
- **test_seed_creates_the_accounts_once_and_signs_in()** (3 connections) — `Hephaestus/apps/api/tests/test_seed_test_accounts.py`
- **test_seed_refuses_production()** (3 connections) — `Hephaestus/apps/api/tests/test_seed_test_accounts.py`
- **workspace()** (2 connections) — `Hephaestus/apps/api/app/seed_test_accounts.py`
- **_sqlite_pragmas()** (1 connections) — `Hephaestus/apps/api/app/db.py`
- **One-time bridge for databases created before Alembic (create_all + ad-hoc…** (1 connections) — `Hephaestus/apps/api/app/db.py`
- **Bring the schema to the latest Alembic revision (cluster 20). Returns what was…** (1 connections) — `Hephaestus/apps/api/app/db.py`
- **Staging test accounts (PRD Q-01): the 13 accounts of "Test environment and test…** (1 connections) — `Hephaestus/apps/api/app/seed_test_accounts.py`
- **Create (or keep) the accounts and workspaces. Returns (email, workspace, role,…** (1 connections) — `Hephaestus/apps/api/app/seed_test_accounts.py`
- **General Command center: Approvals block, Latest result block, and the one-click…** (1 connections) — `Hephaestus/apps/api/tests/test_command_center.py`
- *... and 1 more nodes in this community*

## Relationships

- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (11 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (10 shared connections)
- [Core API Tests](Core_API_Tests.md) (9 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (7 shared connections)
- [Database Models](Database_Models.md) (6 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (6 shared connections)
- [Migration Tests](Migration_Tests.md) (5 shared connections)
- [App Chart Tests](App_Chart_Tests.md) (3 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (3 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (3 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (2 shared connections)
- [Row Level Security Migrations](Row_Level_Security_Migrations.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/db.py`
- `Hephaestus/apps/api/app/seed_test_accounts.py`
- `Hephaestus/apps/api/tests/test_command_center.py`
- `Hephaestus/apps/api/tests/test_seed_test_accounts.py`

## Audit Trail

- EXTRACTED: 142 (97%)
- INFERRED: 4 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*