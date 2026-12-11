# Row Level Security Migrations

> 23 nodes · cohesion 0.14

## Key Concepts

- **sqlalchemy** (111 connections)
- **20261112_9c4e1a7b2d30_row_level_security.py** (8 connections) — `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- **enable_rls()** (5 connections) — `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- **20261114_c4e8a2d6f1b3_kill_switch.py** (5 connections) — `Hephaestus/apps/api/app/migrations/versions/20261114_c4e8a2d6f1b3_kill_switch.py`
- **20261115_d2f6b9e3a5c1_data_stores.py** (5 connections) — `Hephaestus/apps/api/app/migrations/versions/20261115_d2f6b9e3a5c1_data_stores.py`
- **20261117_d9f5b3a7c2e1_data_source_ssh.py** (5 connections) — `Hephaestus/apps/api/app/migrations/versions/20261117_d9f5b3a7c2e1_data_source_ssh.py`
- **20261117_e2a6c4b8d3f0_secret_rotation.py** (5 connections) — `Hephaestus/apps/api/app/migrations/versions/20261117_e2a6c4b8d3f0_secret_rotation.py`
- **20261118_b6e1a8c2d4f7_workspace_require_mfa.py** (5 connections) — `Hephaestus/apps/api/app/migrations/versions/20261118_b6e1a8c2d4f7_workspace_require_mfa.py`
- **_tables()** (4 connections) — `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- **downgrade()** (3 connections) — `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- **_existing_roles()** (3 connections) — `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- **upgrade()** (3 connections) — `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- **upgrade()** (2 connections) — `Hephaestus/apps/api/app/migrations/versions/20261114_c4e8a2d6f1b3_kill_switch.py`
- **upgrade()** (2 connections) — `Hephaestus/apps/api/app/migrations/versions/20261115_d2f6b9e3a5c1_data_stores.py`
- **upgrade()** (2 connections) — `Hephaestus/apps/api/app/migrations/versions/20261117_d9f5b3a7c2e1_data_source_ssh.py`
- **upgrade()** (2 connections) — `Hephaestus/apps/api/app/migrations/versions/20261117_e2a6c4b8d3f0_secret_rotation.py`
- **upgrade()** (2 connections) — `Hephaestus/apps/api/app/migrations/versions/20261118_b6e1a8c2d4f7_workspace_require_mfa.py`
- **Lock one table: RLS on (no policies) and no direct rights for Supabase's public…** (1 connections) — `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- **downgrade()** (1 connections) — `Hephaestus/apps/api/app/migrations/versions/20261114_c4e8a2d6f1b3_kill_switch.py`
- **downgrade()** (1 connections) — `Hephaestus/apps/api/app/migrations/versions/20261115_d2f6b9e3a5c1_data_stores.py`
- **downgrade()** (1 connections) — `Hephaestus/apps/api/app/migrations/versions/20261117_d9f5b3a7c2e1_data_source_ssh.py`
- **downgrade()** (1 connections) — `Hephaestus/apps/api/app/migrations/versions/20261117_e2a6c4b8d3f0_secret_rotation.py`
- **downgrade()** (1 connections) — `Hephaestus/apps/api/app/migrations/versions/20261118_b6e1a8c2d4f7_workspace_require_mfa.py`

## Relationships

- [Alembic Feature Migrations](Alembic_Feature_Migrations.md) (16 shared connections)
- [Core Schema Migrations](Core_Schema_Migrations.md) (12 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (8 shared connections)
- [Data Sources Migration](Data_Sources_Migration.md) (3 shared connections)
- [Platform Settings Migration](Platform_Settings_Migration.md) (3 shared connections)
- [Task Queue Migration](Task_Queue_Migration.md) (3 shared connections)
- [Record Changes Migration](Record_Changes_Migration.md) (3 shared connections)
- [Contact Preferences Migration](Contact_Preferences_Migration.md) (3 shared connections)
- [Auth Tokens Migration](Auth_Tokens_Migration.md) (3 shared connections)
- [Knowledge Base Migration](Knowledge_Base_Migration.md) (3 shared connections)
- [Ontology Schema Migration](Ontology_Schema_Migration.md) (3 shared connections)
- [Action Requests Migration](Action_Requests_Migration.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/app/migrations/versions/20261112_9c4e1a7b2d30_row_level_security.py`
- `Hephaestus/apps/api/app/migrations/versions/20261114_c4e8a2d6f1b3_kill_switch.py`
- `Hephaestus/apps/api/app/migrations/versions/20261115_d2f6b9e3a5c1_data_stores.py`
- `Hephaestus/apps/api/app/migrations/versions/20261117_d9f5b3a7c2e1_data_source_ssh.py`
- `Hephaestus/apps/api/app/migrations/versions/20261117_e2a6c4b8d3f0_secret_rotation.py`
- `Hephaestus/apps/api/app/migrations/versions/20261118_b6e1a8c2d4f7_workspace_require_mfa.py`

## Audit Trail

- EXTRACTED: 143 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*