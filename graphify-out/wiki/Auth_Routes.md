# Auth Routes

> 44 nodes · cohesion 0.13

## Key Concepts

- **audit()** (96 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **routes/auth.py** (62 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **enforce_limit()** (21 connections) — `Hephaestus/apps/api/app/rate_limiter.py`
- **signup()** (19 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **Session** (17 connections)
- **_login_response()** (16 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **Request** (16 connections)
- **change_password()** (14 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **forgot_password()** (14 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **login()** (13 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **post** (13 connections)
- **login_mfa()** (12 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **reset_password()** (11 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **create_key()** (10 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **logout()** (10 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **mfa_disable()** (10 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **password_login_blocked()** (10 connections) — `Hephaestus/apps/api/app/services/sso.py`
- **mfa_enable()** (9 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **mfa_setup()** (8 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **revoke_key()** (8 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **verify_email()** (8 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **logout_all()** (7 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **_refuse_if_sso_required()** (7 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- **Response** (6 connections)
- **_app_link()** (5 connections) — `Hephaestus/apps/api/app/routes/auth.py`
- *... and 19 more nodes in this community*

## Relationships

- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (31 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (28 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (26 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (26 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (12 shared connections)
- [App Routes](App_Routes.md) (8 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (8 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (7 shared connections)
- [SSO Connections & Domains](SSO_Connections_&_Domains.md) (6 shared connections)
- [Fleet Routes](Fleet_Routes.md) (6 shared connections)
- [Ontology Routes](Ontology_Routes.md) (5 shared connections)
- [Test Suite Routes](Test_Suite_Routes.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/app/rate_limiter.py`
- `Hephaestus/apps/api/app/routes/auth.py`
- `Hephaestus/apps/api/app/services/audit.py`
- `Hephaestus/apps/api/app/services/sso.py`

## Audit Trail

- EXTRACTED: 307 (93%)
- INFERRED: 24 (7%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*