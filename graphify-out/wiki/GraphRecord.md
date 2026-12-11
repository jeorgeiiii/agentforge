# GraphRecord

> God node · 130 connections · `Hephaestus/apps/api/app/models.py`

**Community:** [Fleet & Run Access](Fleet_&_Run_Access.md)

## Connections by Relation

### calls
- _setup() `EXTRACTED`
- create_graph() `EXTRACTED`
- _setup() `EXTRACTED`
- duplicate_graph() `EXTRACTED`
- test_the_report_names_agent_model_and_patients_but_never_values() `EXTRACTED`
- _workspace_with_run() `EXTRACTED`
- _workspace() `EXTRACTED`
- test_integrations_catalog_and_saved_keys_stay_in_their_workspace() `EXTRACTED`
- test_ai_written_queries_never_run_only_saved_ones() `EXTRACTED`
- test_data_dictionary_maps_business_concepts_to_this_companys_tables() `EXTRACTED`
- test_workflow_runs_only_reach_their_own_workspaces_database() `EXTRACTED`
- _front_desk_run() `EXTRACTED`
- test_workflows_get_masked_values_and_every_read_is_logged() `EXTRACTED`
- _run_in() `EXTRACTED`
- test_agents_are_told_which_columns_are_masked() `EXTRACTED`
- test_describe_works_through_both_routes() `EXTRACTED`
- test_try_route_and_internal_route() `EXTRACTED`
- test_workflow_reads_of_sensitive_databases_are_audited() `EXTRACTED`
- test_paginate_walks_all_rows_once() `EXTRACTED`
- test_with_transaction_rolls_back_everything_on_error() `EXTRACTED`

### contains
- models.py `EXTRACTED`

### imports
- services/data_sources.py `EXTRACTED`
- services/retention.py `EXTRACTED`
- app_data.py `EXTRACTED`
- test_knowledge.py `EXTRACTED`
- test_api.py `EXTRACTED`
- services/credentials.py `EXTRACTED`
- services/runs.py `EXTRACTED`
- services/graphs.py `EXTRACTED`
- authz.py `EXTRACTED`
- test_objects.py `EXTRACTED`
- data_writes.py `EXTRACTED`
- routes/hephaestus.py `EXTRACTED`
- observability.py `EXTRACTED`
- teams.py `EXTRACTED`
- services/files.py `EXTRACTED`
- internal.py `EXTRACTED`
- triggers.py `EXTRACTED`
- services/registry.py `EXTRACTED`
- test_sensitive_data.py `EXTRACTED`
- services/fleet.py `EXTRACTED`
- *…and 19 more `imports` connection(s) not listed (lowest-degree first to go)*

### inherits
- Base `EXTRACTED`

### references
- build_card() `EXTRACTED`
- _visible() `EXTRACTED`

### uses
- check_sensitive_data() `INFERRED`
- get_graph_by_id() `INFERRED`
- purge_workspace() `INFERRED`
- start_run() `INFERRED`
- can_user_edit_graph() `INFERRED`
- graph_access() `INFERRED`
- prepare_run() `INFERRED`
- rows() `INFERRED`
- list_graphs_for_workspace() `INFERRED`
- get_latest_version_of_graph() `INFERRED`
- _load() `INFERRED`
- update_graph() `INFERRED`
- fleet() `INFERRED`
- delete_workspace() `INFERRED`
- get_published_version() `INFERRED`
- require_manage() `INFERRED`
- _hard_delete_graph() `INFERRED`
- _synthetic_ehr() `INFERRED`
- deactivate_graph_triggers() `INFERRED`
- run_suite() `INFERRED`
- *…and 47 more `uses` connection(s) not listed (lowest-degree first to go)*

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*