# Hash-Chained Audit Log

> 21 nodes · cohesion 0.18

## Key Concepts

- **AuditEventRecord** (66 connections) — `Hephaestus/apps/api/app/models.py`
- **test_audit.py** (17 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_registry.py** (14 connections) — `Hephaestus/apps/api/tests/test_registry.py`
- **_setup()** (8 connections) — `Hephaestus/apps/api/tests/test_registry.py`
- **_workspace()** (7 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **_log()** (5 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_api_key_actor_is_identified()** (5 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_filters_pagination_and_csv_export()** (5 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_hash_chain_detects_edits_deletions_and_truncation()** (5 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_scrubbing_and_audit_failures_never_break_requests()** (5 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_security_relevant_actions_are_recorded_with_actor_and_context()** (5 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **_agent()** (5 connections) — `Hephaestus/apps/api/tests/test_registry.py`
- **test_registry_lists_published_agents_and_owner_edits_the_card()** (5 connections) — `Hephaestus/apps/api/tests/test_registry.py`
- **test_registry_respects_visibility_and_roles()** (5 connections) — `Hephaestus/apps/api/tests/test_registry.py`
- **test_login_events_and_own_activity()** (4 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_only_owners_can_read_the_workspace_log()** (4 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **test_card_is_read_from_the_definition()** (4 connections) — `Hephaestus/apps/api/tests/test_registry.py`
- **Cluster 17 - append-only, hash-chained audit log. Each row's ``hash`` =…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- **Cluster 17: audit log - coverage, attribution, secrecy, access control, tamper…** (1 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **boom()** (1 connections) — `Hephaestus/apps/api/tests/test_audit.py`
- **Agent registry and agent cards (PRD R-05).** (1 connections) — `Hephaestus/apps/api/tests/test_registry.py`

## Relationships

- [Account Management Tests](Account_Management_Tests.md) (18 shared connections)
- [Core API Tests](Core_API_Tests.md) (17 shared connections)
- [Audit Log Export](Audit_Log_Export.md) (8 shared connections)
- [App Chart Tests](App_Chart_Tests.md) (6 shared connections)
- [Data Source Tests](Data_Source_Tests.md) (4 shared connections)
- [Database Models](Database_Models.md) (4 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (3 shared connections)
- [Ontology Action Tests](Ontology_Action_Tests.md) (3 shared connections)
- [HIPAA Access Reports](HIPAA_Access_Reports.md) (3 shared connections)
- [Quota & Retention Tests](Quota_&_Retention_Tests.md) (3 shared connections)
- [HIPAA Access Report Builder](HIPAA_Access_Report_Builder.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/tests/test_audit.py`
- `Hephaestus/apps/api/tests/test_registry.py`

## Audit Trail

- EXTRACTED: 99 (73%)
- INFERRED: 37 (27%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*