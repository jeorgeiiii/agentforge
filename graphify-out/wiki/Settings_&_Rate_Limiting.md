# Settings & Rate Limiting

> 67 nodes · cohesion 0.05

## Key Concepts

- **get_settings()** (222 connections) — `Hephaestus/apps/api/app/config.py`
- **config.py** (68 connections) — `Hephaestus/apps/api/app/config.py`
- **CredentialRecord** (35 connections) — `Hephaestus/apps/api/app/models.py`
- **test_rotation.py** (24 connections) — `Hephaestus/apps/api/tests/test_rotation.py`
- **rotation.py** (19 connections) — `Hephaestus/apps/api/app/services/rotation.py`
- **is_due()** (13 connections) — `Hephaestus/apps/api/app/services/rotation.py`
- **overdue()** (13 connections) — `Hephaestus/apps/api/app/services/rotation.py`
- **passwords.py** (12 connections) — `Hephaestus/apps/api/app/services/passwords.py`
- **client_ip()** (11 connections) — `Hephaestus/apps/api/app/rate_limiter.py`
- **remind()** (11 connections) — `Hephaestus/apps/api/app/services/rotation.py`
- **check_password()** (9 connections) — `Hephaestus/apps/api/app/services/passwords.py`
- **upload_limit.py** (9 connections) — `Hephaestus/apps/api/app/upload_limit.py`
- **test_old_secrets_get_one_inbox_reminder_each_without_the_secret()** (9 connections) — `Hephaestus/apps/api/tests/test_rotation.py`
- **RedisRateLimiter** (8 connections) — `Hephaestus/apps/api/app/rate_limiter.py`
- **signed_upload()** (8 connections) — `Hephaestus/apps/api/app/routes/files.py`
- **.get_redis()** (7 connections) — `Hephaestus/apps/api/app/rate_limiter.py`
- **complete_upload()** (7 connections) — `Hephaestus/apps/api/app/routes/files.py`
- **.check_rate_limit()** (6 connections) — `Hephaestus/apps/api/app/rate_limiter.py`
- **normalise()** (5 connections) — `Hephaestus/apps/api/app/services/passwords.py`
- **_as_utc()** (5 connections) — `Hephaestus/apps/api/app/services/rotation.py`
- **datetime** (5 connections)
- **UploadLimit** (5 connections) — `Hephaestus/apps/api/app/upload_limit.py`
- **.__call__()** (5 connections) — `Hephaestus/apps/api/app/upload_limit.py`
- **test_a_new_secret_resets_the_clock_but_a_rename_does_not()** (5 connections) — `Hephaestus/apps/api/tests/test_rotation.py`
- **Request** (4 connections)
- *... and 42 more nodes in this community*

## Relationships

- [API Auth Dependencies](API_Auth_Dependencies.md) (33 shared connections)
- [Core API Tests](Core_API_Tests.md) (24 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (18 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (16 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (16 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (14 shared connections)
- [Sensitive Data Guard](Sensitive_Data_Guard.md) (14 shared connections)
- [Auth Routes](Auth_Routes.md) (12 shared connections)
- [Database Init & Seeding](Database_Init_&_Seeding.md) (11 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (10 shared connections)
- [Data Store Tests](Data_Store_Tests.md) (9 shared connections)
- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (8 shared connections)

## Source Files

- `Hephaestus/apps/api/app/config.py`
- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/rate_limiter.py`
- `Hephaestus/apps/api/app/routes/files.py`
- `Hephaestus/apps/api/app/routes/sso.py`
- `Hephaestus/apps/api/app/schemas.py`
- `Hephaestus/apps/api/app/services/passwords.py`
- `Hephaestus/apps/api/app/services/rotation.py`
- `Hephaestus/apps/api/app/upload_limit.py`
- `Hephaestus/apps/api/tests/test_api.py`
- `Hephaestus/apps/api/tests/test_rotation.py`
- `Hephaestus/apps/core/agentforge_core/data_blocks.py`

## Audit Trail

- EXTRACTED: 474 (96%)
- INFERRED: 21 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*