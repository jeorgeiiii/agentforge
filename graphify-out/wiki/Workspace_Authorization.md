# Workspace Authorization

> 48 nodes · cohesion 0.09

## Key Concepts

- **Forbidden** (68 connections) — `Hephaestus/apps/api/app/services/common.py`
- **authz.py** (60 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **MembershipRecord** (40 connections) — `Hephaestus/apps/api/app/models.py`
- **Session** (20 connections)
- **role_has()** (20 connections) — `Hephaestus/apps/api/app/services/permissions.py`
- **graph_access()** (18 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **list_graphs_for_workspace()** (13 connections) — `Hephaestus/apps/api/app/services/graphs.py`
- **create_workspace()** (12 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **list_workspaces_for_user()** (12 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **can_user_view_graph()** (11 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **matrix_view()** (11 connections) — `Hephaestus/apps/api/app/services/permissions.py`
- **add_member_to_workspace()** (10 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **item_access()** (10 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **require_role()** (10 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **change_member_role()** (9 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **remove_member_from_workspace()** (8 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **save_matrix()** (8 connections) — `Hephaestus/apps/api/app/services/permissions.py`
- **_assistant_workspace()** (7 connections) — `Hephaestus/apps/api/app/routes/hephaestus.py`
- **require_builder()** (7 connections) — `Hephaestus/apps/api/app/routes/hephaestus.py`
- **has_graph_access()** (7 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **can_user_manage_graph()** (6 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **list_members_of_workspace()** (6 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **_membership()** (6 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **_require_members()** (6 connections) — `Hephaestus/apps/api/app/services/authz.py`
- **matrix_for()** (6 connections) — `Hephaestus/apps/api/app/services/permissions.py`
- *... and 23 more nodes in this community*

## Relationships

- [Fleet & Run Access](Fleet_&_Run_Access.md) (30 shared connections)
- [Apps Service](Apps_Service.md) (20 shared connections)
- [Graph Versions & Sharing](Graph_Versions_&_Sharing.md) (19 shared connections)
- [Workspace Settings & GDPR](Workspace_Settings_&_GDPR.md) (15 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (14 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (11 shared connections)
- [Email & Invitations](Email_&_Invitations.md) (10 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (9 shared connections)
- [Tasks & Follow-ups](Tasks_&_Follow-ups.md) (8 shared connections)
- [App Data Validation](App_Data_Validation.md) (8 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (7 shared connections)
- [Database Init & Seeding](Database_Init_&_Seeding.md) (6 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/routes/hephaestus.py`
- `Hephaestus/apps/api/app/services/authz.py`
- `Hephaestus/apps/api/app/services/common.py`
- `Hephaestus/apps/api/app/services/graphs.py`
- `Hephaestus/apps/api/app/services/permissions.py`
- `Hephaestus/apps/api/tests/test_actions.py`
- `Hephaestus/apps/api/tests/test_apps.py`
- `Hephaestus/apps/api/tests/test_knowledge.py`
- `Hephaestus/apps/api/tests/test_ontology.py`
- `Hephaestus/apps/api/tests/test_permissions.py`

## Audit Trail

- EXTRACTED: 310 (90%)
- INFERRED: 36 (10%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*