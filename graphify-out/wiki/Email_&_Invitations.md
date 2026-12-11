# Email & Invitations

> 37 nodes · cohesion 0.12

## Key Concepts

- **teams.py** (45 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **invite_member_by_email()** (20 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **InvitationRecord** (17 connections) — `Hephaestus/apps/api/app/models.py`
- **mailer.py** (17 connections) — `Hephaestus/apps/api/app/services/mailer.py`
- **accept_invitation()** (14 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **delete_workspace()** (13 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **Session** (11 connections)
- **preview_invitation()** (10 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **send_email()** (9 connections) — `Hephaestus/apps/api/app/services/mailer.py`
- **transfer_ownership()** (9 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **invitation_status()** (8 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **restore_workspace()** (8 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **revoke_invitation()** (8 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **update_workspace_settings()** (8 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **_workspace()** (8 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **invitation_to_dict()** (7 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **_invite_by_token()** (7 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **list_invitations()** (7 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **_send_smtp()** (6 connections) — `Hephaestus/apps/api/app/services/mailer.py`
- **Any** (5 connections)
- **starlette_concurrency** (5 connections)
- **MailError** (4 connections) — `Hephaestus/apps/api/app/services/mailer.py`
- **_sha256()** (4 connections) — `Hephaestus/apps/api/app/services/teams.py`
- **smtplib** (2 connections)
- **ssl** (2 connections)
- *... and 12 more nodes in this community*

## Relationships

- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (16 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (13 shared connections)
- [Workspace Authorization](Workspace_Authorization.md) (10 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (7 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (7 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (7 shared connections)
- [Tasks & Follow-ups](Tasks_&_Follow-ups.md) (7 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (7 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (6 shared connections)
- [Core API Tests](Core_API_Tests.md) (5 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (4 shared connections)
- [Database Models](Database_Models.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/services/mailer.py`
- `Hephaestus/apps/api/app/services/teams.py`

## Audit Trail

- EXTRACTED: 161 (86%)
- INFERRED: 26 (14%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*