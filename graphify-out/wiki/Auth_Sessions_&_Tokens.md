# Auth Sessions & Tokens

> 56 nodes · cohesion 0.08

## Key Concepts

- **now_utc()** (120 connections) — `Hephaestus/apps/api/app/services/common.py`
- **services/auth.py** (59 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **secrets** (23 connections)
- **Session** (17 connections)
- **accept_invitation_new_account()** (15 connections) — `Hephaestus/apps/api/app/routes/workspaces.py`
- **create_user()** (15 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **find_user_by_email()** (13 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **SessionRecord** (11 connections) — `Hephaestus/apps/api/app/models.py`
- **consume_token()** (11 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **issue_token()** (11 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **set_password()** (11 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **ApiKeyRecord** (9 connections) — `Hephaestus/apps/api/app/models.py`
- **create_session()** (9 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **_sha256()** (9 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **validate_session()** (9 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **find_user_by_id()** (8 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **hash_password()** (8 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **verify_password()** (8 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **AuthTokenRecord** (7 connections) — `Hephaestus/apps/api/app/models.py`
- **create_api_key()** (7 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **email_allowed()** (7 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **revoke_all_sessions_for_user()** (7 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **revoke_session()** (7 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **validate_api_key()** (7 connections) — `Hephaestus/apps/api/app/services/auth.py`
- **check_login()** (6 connections) — `Hephaestus/apps/api/app/services/auth.py`
- *... and 31 more nodes in this community*

## Relationships

- [Auth Routes](Auth_Routes.md) (26 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (21 shared connections)
- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (17 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (14 shared connections)
- [Email & Invitations](Email_&_Invitations.md) (13 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (11 shared connections)
- [Database Models](Database_Models.md) (9 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (9 shared connections)
- [SSO Connections & Domains](SSO_Connections_&_Domains.md) (8 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (8 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (8 shared connections)
- [Knowledge Base Service](Knowledge_Base_Service.md) (7 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/routes/workspaces.py`
- `Hephaestus/apps/api/app/services/auth.py`
- `Hephaestus/apps/api/app/services/common.py`

## Audit Trail

- EXTRACTED: 334 (94%)
- INFERRED: 20 (6%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*