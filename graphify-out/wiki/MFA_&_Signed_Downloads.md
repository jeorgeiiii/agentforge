# MFA & Signed Downloads

> 41 nodes · cohesion 0.09

## Key Concepts

- **mfa.py** (32 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **base64** (26 connections)
- **storage.py** (26 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **time** (26 connections)
- **LocalStorage** (13 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **hmac** (12 connections)
- **enable()** (10 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **check_code()** (9 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **verify_token()** (9 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **issue_token()** (8 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **start_setup()** (8 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **user_from_token()** (8 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **._path()** (8 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **matching_step()** (7 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **sign_token()** (7 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **_code()** (6 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **disable()** (6 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **signed_download()** (5 connections) — `Hephaestus/apps/api/app/routes/files.py`
- **_stream()** (5 connections) — `Hephaestus/apps/api/app/routes/files.py`
- **Session** (5 connections)
- **content_disposition()** (5 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **_signing_key()** (5 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **_hash()** (4 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **new_secret()** (4 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **.get()** (3 connections) — `Hephaestus/apps/api/app/services/storage.py`
- *... and 16 more nodes in this community*

## Relationships

- [API Auth Dependencies](API_Auth_Dependencies.md) (13 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (12 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (11 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (10 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (9 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (9 shared connections)
- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (7 shared connections)
- [Auth Routes](Auth_Routes.md) (7 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (6 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (5 shared connections)
- [SSH Tunnels](SSH_Tunnels.md) (5 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (5 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/files.py`
- `Hephaestus/apps/api/app/services/mfa.py`
- `Hephaestus/apps/api/app/services/storage.py`

## Audit Trail

- EXTRACTED: 200 (97%)
- INFERRED: 7 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*