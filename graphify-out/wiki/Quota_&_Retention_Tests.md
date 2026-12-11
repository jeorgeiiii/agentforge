# Quota & Retention Tests

> 25 nodes · cohesion 0.15

## Key Concepts

- **test_retention.py** (32 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **RunEventRecord** (30 connections) — `Hephaestus/apps/api/app/models.py`
- **test_quotas.py** (17 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **_owner_with_graph()** (9 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_idle_memory_and_deleted_graphs_are_purged()** (9 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_gdpr_account_deletion()** (8 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_run_payloads_are_compacted_then_rows_deleted()** (8 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **_retention()** (7 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **_setup()** (6 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **_finished_run_with_events()** (6 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_audit_pruning_keeps_the_chain_verifiable()** (6 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **_add_run()** (5 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **_login()** (5 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_limits_endpoint_and_operator_overrides()** (4 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **test_run_start_is_refused_over_quota()** (4 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **test_policy_defaults_overrides_and_validation()** (4 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_secret_values_are_masked_when_events_are_stored()** (4 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_llm_quota_check_for_the_worker()** (3 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **test_ratelimit_headers_and_fail_closed()** (3 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **test_last_owner_of_shared_workspace_cannot_delete_account()** (3 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **Cluster 11 - append-only event log of a run (what the live view streams).…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- **Cluster 13: per-workspace quotas, limits endpoint, LLM quota check, RateLimit…** (1 connections) — `Hephaestus/apps/api/tests/test_quotas.py`
- **Cluster 18: retention policies, cleanup jobs (with time travel), audit pruning,…** (1 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **Time travel expires sessions (the cleanup job then deletes them) - log in again…** (1 connections) — `Hephaestus/apps/api/tests/test_retention.py`
- **test_retention_endpoint_is_operator_only_and_dry_run_by_default()** (1 connections) — `Hephaestus/apps/api/tests/test_retention.py`

## Relationships

- [Account Management Tests](Account_Management_Tests.md) (14 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (12 shared connections)
- [Core API Tests](Core_API_Tests.md) (10 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (7 shared connections)
- [Run Routes](Run_Routes.md) (5 shared connections)
- [Observability & Tracing](Observability_&_Tracing.md) (4 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (4 shared connections)
- [Database Models](Database_Models.md) (4 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (3 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (3 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (3 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (3 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/tests/test_quotas.py`
- `Hephaestus/apps/api/tests/test_retention.py`

## Audit Trail

- EXTRACTED: 109 (83%)
- INFERRED: 23 (17%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*