# Credentials & OAuth Routes

> 60 nodes · cohesion 0.08

## Key Concepts

- **services/credentials.py** (65 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **encrypt_value()** (33 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **routes/credentials.py** (32 connections) — `Hephaestus/apps/api/app/routes/credentials.py`
- **handle_oauth_callback()** (14 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **refresh_oauth_token()** (14 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **urllib_parse** (14 connections)
- **start_oauth_flow()** (13 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **Session** (12 connections)
- **check_access()** (11 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **load_credential()** (11 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **rotate_master_key()** (11 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **credential()** (10 connections) — `Hephaestus/apps/api/app/routes/internal.py`
- **create_credential()** (10 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **update_credential()** (10 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **Session** (9 connections)
- **check_credential_for_run()** (9 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **_keyring()** (9 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **OAuthStateRecord** (8 connections) — `Hephaestus/apps/api/app/models.py`
- **refresh()** (8 connections) — `Hephaestus/apps/api/app/routes/credentials.py`
- **get_credential()** (8 connections) — `Hephaestus/apps/api/app/services/credentials.py`
- **_audit()** (7 connections) — `Hephaestus/apps/api/app/routes/credentials.py`
- **create_credential()** (7 connections) — `Hephaestus/apps/api/app/routes/credentials.py`
- **delete_credential()** (7 connections) — `Hephaestus/apps/api/app/routes/credentials.py`
- **_oauth_page()** (7 connections) — `Hephaestus/apps/api/app/routes/credentials.py`
- **oauth_start()** (7 connections) — `Hephaestus/apps/api/app/routes/credentials.py`
- *... and 35 more nodes in this community*

## Relationships

- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (18 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (15 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (14 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (10 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (9 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (9 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (9 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (8 shared connections)
- [Sensitive Data Guard](Sensitive_Data_Guard.md) (7 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (6 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (6 shared connections)
- [Internal Worker API](Internal_Worker_API.md) (4 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/routes/credentials.py`
- `Hephaestus/apps/api/app/routes/internal.py`
- `Hephaestus/apps/api/app/services/credentials.py`

## Audit Trail

- EXTRACTED: 295 (95%)
- INFERRED: 14 (5%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*