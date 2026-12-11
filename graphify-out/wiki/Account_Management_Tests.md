# Account Management Tests

> 53 nodes · cohesion 0.09

## Key Concepts

- **_headers()** (364 connections) — `Hephaestus/apps/api/tests/test_api.py`
- **test_graph_routes.py** (25 connections) — `Hephaestus/apps/api/tests/test_graph_routes.py`
- **test_accounts.py** (22 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_mfa.py** (15 connections) — `Hephaestus/apps/api/tests/test_mfa.py`
- **test_tasks.py** (14 connections) — `Hephaestus/apps/api/tests/test_tasks.py`
- **settings()** (11 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_chat_messages.py** (10 connections) — `Hephaestus/apps/api/tests/test_chat_messages.py`
- **_turn_on()** (9 connections) — `Hephaestus/apps/api/tests/test_mfa.py`
- **_workspace_with_run()** (9 connections) — `Hephaestus/apps/api/tests/test_tasks.py`
- **code_at()** (7 connections) — `Hephaestus/apps/api/app/services/mfa.py`
- **_member()** (7 connections) — `Hephaestus/apps/api/tests/test_graph_routes.py`
- **test_forgot_password_is_neutral_single_use_and_signs_everyone_out()** (6 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **_login()** (5 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_change_password_needs_the_current_one_and_ends_other_sessions()** (5 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_only_the_newest_reset_link_works_and_links_expire()** (5 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_password_rules_follow_nist()** (5 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_signup_with_verification_is_neutral_and_needs_the_link()** (5 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_agent_memory_is_not_reachable_through_assistant_history()** (5 connections) — `Hephaestus/apps/api/tests/test_chat_messages.py`
- **_password_step()** (5 connections) — `Hephaestus/apps/api/tests/test_mfa.py`
- **test_a_workspace_can_require_two_step_sign_in()** (5 connections) — `Hephaestus/apps/api/tests/test_mfa.py`
- **test_the_password_alone_gives_no_session_when_two_step_is_on()** (5 connections) — `Hephaestus/apps/api/tests/test_mfa.py`
- **_link_token()** (4 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **_me()** (4 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_hephaestus_is_only_for_signed_in_builders()** (4 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- **test_invitations_respect_the_domain_list_and_new_people_set_a_password()** (4 connections) — `Hephaestus/apps/api/tests/test_accounts.py`
- *... and 28 more nodes in this community*

## Relationships

- [Core API Tests](Core_API_Tests.md) (67 shared connections)
- [App Chart Tests](App_Chart_Tests.md) (46 shared connections)
- [Knowledge Tests & Env Config](Knowledge_Tests_&_Env_Config.md) (41 shared connections)
- [Data Source Tests](Data_Source_Tests.md) (20 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (18 shared connections)
- [HelixDB Graph Sync Tests](HelixDB_Graph_Sync_Tests.md) (16 shared connections)
- [Auto Test Question Suites](Auto_Test_Question_Suites.md) (15 shared connections)
- [Data Store Tests](Data_Store_Tests.md) (14 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (14 shared connections)
- [Ontology Action Tests](Ontology_Action_Tests.md) (11 shared connections)
- [SSO Login Tests](SSO_Login_Tests.md) (11 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (10 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/mfa.py`
- `Hephaestus/apps/api/tests/test_accounts.py`
- `Hephaestus/apps/api/tests/test_api.py`
- `Hephaestus/apps/api/tests/test_chat_messages.py`
- `Hephaestus/apps/api/tests/test_graph_routes.py`
- `Hephaestus/apps/api/tests/test_mfa.py`
- `Hephaestus/apps/api/tests/test_tasks.py`

## Audit Trail

- EXTRACTED: 508 (99%)
- INFERRED: 4 (1%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*