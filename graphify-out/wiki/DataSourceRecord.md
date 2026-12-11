# DataSourceRecord

> God node · 113 connections · `Hephaestus/apps/api/app/models.py`

**Community:** [Company Database Connections](Company_Database_Connections.md)

## Connections by Relation

### calls
- provision_postgres() `EXTRACTED`
- provision_duckdb() `EXTRACTED`
- _setup() `EXTRACTED`
- create_source() `EXTRACTED`
- _setup() `EXTRACTED`
- test_contains_on_numbers_and_the_mysql_dialect() `EXTRACTED`

### contains
- models.py `EXTRACTED`

### imports
- services/data_sources.py `EXTRACTED`
- test_data_stores.py `EXTRACTED`
- services/retention.py `EXTRACTED`
- app_data.py `EXTRACTED`
- services/ontology.py `EXTRACTED`
- test_objects.py `EXTRACTED`
- data_stores.py `EXTRACTED`
- data_writes.py `EXTRACTED`
- graph_sync.py `EXTRACTED`
- services/actions.py `EXTRACTED`
- objects.py `EXTRACTED`
- test_graph_objects.py `EXTRACTED`
- test_graph_sync.py `EXTRACTED`
- store_import.py `EXTRACTED`
- services/registry.py `EXTRACTED`
- test_sensitive_data.py `EXTRACTED`
- test_suites.py `EXTRACTED`
- api/tests/test_ontology.py `EXTRACTED`
- sensitive.py `EXTRACTED`
- test_rotation.py `EXTRACTED`
- *…and 2 more `imports` connection(s) not listed (lowest-degree first to go)*

### inherits
- Base `EXTRACTED`

### rationale_for
- A company's own database, connected READ-ONLY so agents can look things up… `EXTRACTED`

### references
- property_masks() `EXTRACTED`
- _source() `EXTRACTED`
- compile_find() `EXTRACTED`
- query_sql() `EXTRACTED`

### uses
- run_query() `INFERRED`
- update_source() `INFERRED`
- check_sensitive_data() `INFERRED`
- open_duckdb() `INFERRED`
- purge_workspace() `INFERRED`
- source_to_dict() `INFERRED`
- write_changes() `INFERRED`
- refresh_schema() `INFERRED`
- _publish_definition() `INFERRED`
- ssh_of() `INFERRED`
- get_source() `INFERRED`
- proposal_for() `INFERRED`
- _current_values() `INFERRED`
- set_write_url() `INFERRED`
- propose_from_database() `INFERRED`
- overdue() `INFERRED`
- plan() `INFERRED`
- delete_store() `INFERRED`
- _sensitive_object_types() `INFERRED`
- duckdb_select() `INFERRED`
- *…and 58 more `uses` connection(s) not listed (lowest-degree first to go)*

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*