# ServiceError

> God node · 341 connections · `Hephaestus/apps/api/app/services/common.py`

**Community:** [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md)

## Connections by Relation

### calls
- decrypt_value() `EXTRACTED`
- run_query() `EXTRACTED`
- update_source() `EXTRACTED`
- provision_postgres() `EXTRACTED`
- check_sensitive_data() `EXTRACTED`
- get_storage() `EXTRACTED`
- run_request() `EXTRACTED`
- import_file() `EXTRACTED`
- open_duckdb() `EXTRACTED`
- discover() `EXTRACTED`
- start_run() `EXTRACTED`
- invite_member_by_email() `EXTRACTED`
- signup() `EXTRACTED`
- approve() `EXTRACTED`
- provision_duckdb() `EXTRACTED`
- _improve_with_ai() `EXTRACTED`
- get_temporal_client() `EXTRACTED`
- prepare_run() `EXTRACTED`
- _check_host() `EXTRACTED`
- write_changes() `EXTRACTED`
- *…and 199 more `calls` connection(s) not listed (lowest-degree first to go)*

### contains
- common.py `EXTRACTED`

### imports
- services/data_sources.py `EXTRACTED`
- app/main.py `EXTRACTED`
- services/knowledge.py `EXTRACTED`
- test_data_stores.py `EXTRACTED`
- services/retention.py `EXTRACTED`
- app_data.py `EXTRACTED`
- services/audit.py `EXTRACTED`
- services/credentials.py `EXTRACTED`
- routes/auth.py `EXTRACTED`
- services/runs.py `EXTRACTED`
- services/apps.py `EXTRACTED`
- services/graphs.py `EXTRACTED`
- authz.py `EXTRACTED`
- services/auth.py `EXTRACTED`
- services/ontology.py `EXTRACTED`
- test_objects.py `EXTRACTED`
- data_stores.py `EXTRACTED`
- data_writes.py `EXTRACTED`
- graph_sync.py `EXTRACTED`
- services/actions.py `EXTRACTED`
- *…and 49 more `imports` connection(s) not listed (lowest-degree first to go)*

### inherits
- NotFound `EXTRACTED`
- Forbidden `EXTRACTED`
- Conflict `EXTRACTED`
- GraphUnavailable `EXTRACTED`
- GraphStale `EXTRACTED`
- QuotaExceeded `EXTRACTED`
- Exception `EXTRACTED`

### method
- .__init__() `EXTRACTED`

### rationale_for
- Raised by services; routes translate it to an HTTP error. `EXTRACTED`

### references
- service_error_handler() `EXTRACTED`

### uses
- HttpHelix `INFERRED`
- sync_workspace() `INFERRED`
- LocalStorage `INFERRED`
- S3Storage `INFERRED`
- publish() `INFERRED`
- deactivate_graph_triggers() `INFERRED`
- sync_triggers_for_graph() `INFERRED`
- stale_types() `INFERRED`
- delete_schedule_for_graph() `INFERRED`
- test_a_second_decision_while_one_is_being_applied_is_refused() `INFERRED`
- test_store_roles_cannot_reach_other_data() `INFERRED`
- test_editors_cannot_import() `INFERRED`
- test_store_roles_get_permission_denied_on_real_tables() `INFERRED`
- test_mask_change_blocks_search_until_resynced() `INFERRED`
- test_bad_requests_are_refused() `INFERRED`
- test_csv_into_postgres_and_failed_import_is_rolled_back() `INFERRED`
- test_excel_first_sheet_or_named_sheet() `INFERRED`
- test_actions_keep_to_the_mappings_row_filter() `INFERRED`
- test_bad_runs_are_refused() `INFERRED`
- test_outsiders_and_people_without_the_key() `INFERRED`
- *…and 22 more `uses` connection(s) not listed (lowest-degree first to go)*

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*