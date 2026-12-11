# Graph Report - agentforge  (2026-11-19)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 6542 nodes · 20098 edges · 239 communities (184 shown, 55 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 1280 edges (avg confidence: 0.91)
- Token cost: 92,257 input · 3,103 output

## Community Hubs (Navigation)
- Security & Team Invites
- Admin & Role Pages
- API Auth Dependencies
- Workspace Authorization
- Triggers & Run Starting
- Internal Worker API
- App Chart Tests
- App Builder UI
- Worker Activities & Connectors
- Graph Versions & Sharing
- Fleet & Run Access
- Knowledge Tests & Env Config
- Finance Demo Database Schema
- Integrations Catalog
- Database Init & Seeding
- Files, Audit & Policy Pages
- Ontology Core Model
- Node Execution & Classify Tests
- SSO Connections & Domains
- Environment Variables
- Core API Tests
- Graph Editor Auto-Layout
- Temporal Workflow Activities
- API Environment Config
- Agent Loop Runtime
- Chat Memory Service
- Auth Sessions & Tokens
- Scheduling & Booking Blocks
- Built-in Node Specs
- Agent Blocks & Approvals UI
- Healthcare Agent Definitions
- FHIR Configuration & Resources
- Physician App Definition
- Hephaestus API Routes
- App Data Validation
- Marketing Content & Run Log
- Auto-Generated Test Suites
- Knowledge Base Service
- FHIR Client
- Product Modules Admin
- Ontology Service
- Login & Password Pages
- Record Write Planning
- Data Dictionary & Import UI
- Agent Node Tests
- Data Cleaning Blocks
- SSH Tunnels
- Ontology Editor Page
- Credentials & OAuth Routes
- Object Explorer & Service Errors
- Root Layout & Module Gating
- Request Context & Error Handlers
- Action Approvals & Retention
- Role Templates & FHIR Simulator
- Data Source Routes
- Data Context & Assistant Guide
- Managed Data Stores
- Auth Routes
- Chart & Object Blocks
- Ontology Action Tests
- Hephaestus Graph Assistant
- Knowledge Routes
- Web Package Dependencies
- Email & Invitations
- Apps Service
- HelixDB Graph Sync
- Tool & Key Pickers
- Test Fixtures & SSRF Guard
- Database Models
- App Routes
- Graph Routes
- Run Routes
- Graph Compiler & Validation
- Expression Evaluator
- Schema Discovery
- Agent Registry Cards
- AI Building Blocks
- Workflow Rehearsal Tests
- Tasks & Follow-ups
- Workspace Settings & GDPR
- Fake Model Fixtures
- Synthetic Practice Data
- Fake Temporal Client
- Sensitive Data Guard
- Data Source Tests
- Test Suite Routes
- Data Store Tests
- Claude Chat API
- Workspace Usage & Limits
- Fake Claude Client
- Store File Imports
- Conversation Memory Storage
- Object Request Tests
- Docker Network Configuration
- Production Settings Checks
- Hephaestus Chat Client
- Industry Packs & Concepts
- In-Memory Graph Store
- HelixDB HTTP Client
- Object Count Requests
- HIPAA Access Reports
- Column Masking
- Core Schema Migrations
- Document Text Extraction
- Ontology Routes
- App Graph Blocks
- Production Docker Compose
- Hash-Chained Audit Log
- TypeScript Config
- Deployment Environment Variables
- Docker Logging Configuration
- HelixDB Store Tests
- Alembic Feature Migrations
- Contact Consent Preferences
- HelixDB Graph Sync Tests
- Multi-Agent Delegation Tests
- Demo Recording Script
- Graph Store Interface
- Observability & Tracing
- Audit Log Export
- Run Observability Tests
- Company Database Connections
- Auto Test Question Suites
- Cited Summary Blocks
- Run History Pages
- App Object Blocks
- Quota & Retention Tests
- Web Build Configuration
- Migration Tests
- Account Management Tests
- Config Validators
- Record Update Approvals
- Clinic Masked Views
- CI Postgres Service
- CI Workflow Steps
- Fundamentals Check Script
- Graph Object Search Tests
- CI Pipeline Config
- Docker Volumes
- Service Dependencies Config
- Redis Healthcheck
- SSO Login Tests
- App Block Validation
- Web Service Config
- Nimbus Data Generator
- File Storage & Downloads
- Settings & Rate Limiting
- Redis Service Config
- Postgres Environment Variables
- Claude Adapter
- Fleet Kill Switch Tests
- Env File Loading
- CI Cache Settings
- S3 Storage Backend
- MFA & Signed Downloads
- Worker CI Job
- HelixDB Service Config
- Postgres Service Config
- MCP Read-Only Tools
- Fleet Routes
- Docker Build Args
- Service Dependencies
- Permissions and Ownership
- Clinic Database Schema
- Workflow Test Fixtures
- Nimbus Finance Schema
- Memory Session Routes
- Route Security Tests
- Dev Startup Script
- Row Level Security Migrations
- Text Embeddings
- Next.js Config
- Citation Verification
- HIPAA Access Report Builder
- Agent Router Tests
- Demo Chapter Runner
- Core CI Job
- Web CI Job
- Cross-Browser Tests
- CI Secrets Job
- CI Triggers
- MCP Client Session
- Alembic Environment
- Network Test Fixtures
- AgentForge Service Packages
- Build Script
- Backup Script
- Stores Role Setup Script
- LLM Relay Streaming
- Chat Webhook Handlers
- Data Sources Migration
- Agent SQL Rules
- Platform Settings Migration
- Task Queue Migration
- Record Changes Migration
- Contact Preferences Migration
- Auth Tokens Migration
- Knowledge Base Migration
- Clinic Data Generator
- Ontology Schema Migration
- Action Requests Migration
- Worker Environment Variables
- Test Suites Migration
- Mailpit Docker Service
- SSH Tunnel Check
- MFA Schema Migration
- Unexpected Error Handling
- Fake Provider Fixture
- Fake API and Vault
- Fake Provider Recorder
- App Logo Endpoint
- Worker Sync Serialization Tests
- Security Headers Tests
- Database Readiness Tests

## God Nodes (most connected - your core abstractions)
1. `_headers()` - 364 edges
2. `ServiceError` - 341 edges
3. `get_settings()` - 222 edges
4. `_signup()` - 166 edges
5. `request()` - 153 edges
6. `GraphRecord` - 130 edges
7. `RunRecord` - 123 edges
8. `now_utc()` - 120 edges
9. `DataSourceRecord` - 113 edges
10. `UserRecord` - 105 edges

## Surprising Connections (you probably didn't know these)
- `test_credentials_are_encrypted_and_never_returned()` --uses--> `CredentialRecord`  [INFERRED]
  Hephaestus/apps/api/tests/test_api.py → Hephaestus/apps/api/app/models.py
- `fake_client()` --calls--> `FakeTemporal`  [INFERRED]
  Hephaestus/apps/api/tests/test_observability.py → Hephaestus/apps/api/tests/test_fleet.py
- `fake_post()` --calls--> `reply()`  [INFERRED]
  Hephaestus/apps/api/tests/test_helix.py → Hephaestus/demo/llm_stub/app.py
- `post()` --indirect_call--> `reply()`  [INFERRED]
  Hephaestus/apps/api/tests/test_discovery.py → Hephaestus/apps/core/tests/test_router.py
- `_assistant_workspace()` --uses--> `GraphRecord`  [INFERRED]
  Hephaestus/apps/api/app/routes/hephaestus.py → Hephaestus/apps/api/app/models.py

## Import Cycles
- 2-file cycle: `Hephaestus/apps/api/app/services/graph_sync.py -> Hephaestus/apps/api/app/services/objects.py -> Hephaestus/apps/api/app/services/graph_sync.py`

## Communities (239 total, 55 thin omitted)

### Community 0 - "Security & Team Invites"
Cohesion: 0.03
Nodes (152): SecurityPage(), submit(), TwoStep(), InviteForm(), send(), RequireTwoStep(), toggle(), ROLE_WORDS (+144 more)

### Community 1 - "Admin & Role Pages"
Cohesion: 0.05
Nodes (97): AccountLayout(), PAGES, AdminLayout(), PAGES, MODULES, RolesPage(), save(), same() (+89 more)

### Community 2 - "API Auth Dependencies"
Cohesion: 0.06
Nodes (25): _api_key_from_request(), current_user_and_id(), current_user_id(), get_current_user(), get_db(), get_optional_user(), require_internal_token(), session_token_from_request() (+17 more)

### Community 3 - "Workspace Authorization"
Cohesion: 0.09
Nodes (35): MembershipRecord, _assistant_workspace(), require_builder(), add_member_to_workspace(), can_user_manage_graph(), can_user_view_graph(), change_member_role(), _check_role() (+27 more)

### Community 4 - "Triggers & Run Starting"
Cohesion: 0.13
Nodes (18): TriggerRecord, get_temporal_client(), start_run(), wait_for_run_result(), activate_graph_triggers(), _active_trigger(), create_schedule_for_graph(), create_webhook_for_graph() (+10 more)

### Community 5 - "Internal Worker API"
Cohesion: 0.14
Nodes (13): access_log(), checkpoint(), events_append(), file_bytes(), file_store(), fire(), llm_quota(), memory_append() (+5 more)

### Community 6 - "App Chart Tests"
Cohesion: 0.08
Nodes (75): _app(), _chart_def(), _object_chart_app(), test_chart_column_case_is_resolved(), test_fractions_are_not_hidden(), test_non_finite_text_y_is_skipped(), test_object_chart_needs_data_view(), test_object_chart_points_and_small_values() (+67 more)

### Community 7 - "App Builder UI"
Cohesion: 0.05
Nodes (70): PublishedApp(), AppBuilder(), addBlock(), addPage(), addQuery(), openVersions(), publish(), rollback() (+62 more)

### Community 8 - "Worker Activities & Connectors"
Cohesion: 0.04
Nodes (63): rows_from(), _api_detail(), _auth_headers(), chat_completion(), _check_rules(), _classify(), _clean_table(), _connector() (+55 more)

### Community 9 - "Graph Versions & Sharing"
Cohesion: 0.12
Nodes (26): GraphShareRecord, GraphVersionRecord, default_workspace_for_user(), create_graph(), delete_graph(), duplicate_graph(), get_latest_version_of_graph(), get_published_version() (+18 more)

### Community 10 - "Fleet & Run Access"
Cohesion: 0.08
Nodes (40): GraphRecord, RunRecord, can_user_edit_graph(), NotFound, workspace_of_run(), check_write_is_a_workflow_step(), _saved_definition(), check_not_paused() (+32 more)

### Community 11 - "Knowledge Tests & Env Config"
Cohesion: 0.09
Nodes (58): env_files(), _agent_bodies(), _approve_doc(), _kb(), _knowledge_graph(), _page(), _approve(), _bundle() (+50 more)

### Community 12 - "Finance Demo Database Schema"
Cohesion: 0.06
Nodes (75): accounting_periods, approval_matrix, approvals, asset_depreciation, attendance_monthly, audit_findings, bank_accounts, bank_transactions (+67 more)

### Community 13 - "Integrations Catalog"
Cohesion: 0.07
Nodes (38): catalog(), integration(), register_builtin_connectors(), auth_headers(), build_request(), check_connector(), Connector, connector_schema() (+30 more)

### Community 14 - "Database Init & Seeding"
Cohesion: 0.12
Nodes (15): _adopt_legacy_columns(), _alembic_config(), initialize_database(), _make_engine(), main(), plus_address(), seed(), workspace() (+7 more)

### Community 15 - "Files, Audit & Policy Pages"
Cohesion: 0.07
Nodes (49): FilesPage(), remove(), upload(), ActivityPage(), runCheck(), AREAS, describe(), DataPage() (+41 more)

### Community 16 - "Ontology Core Model"
Cohesion: 0.17
Nodes (19): _action(), _guess_type(), _link_target(), _mapping(), _name(), _priority(), _property(), seed_from_concepts() (+11 more)

### Community 17 - "Node Execution & Classify Tests"
Cohesion: 0.03
Nodes (59): is_connector(), ConnectorRetryableError, execute_node(), _request(), test_a_list_is_classified_in_batches(), test_azure_openai_key_goes_in_the_api_key_header(), test_one_message_is_classified_and_routed(), _request() (+51 more)

### Community 18 - "SSO Connections & Domains"
Cohesion: 0.07
Nodes (31): SsoConnectionRecord, SsoDomainRecord, add_domain(), _audit(), delete_sso(), discover(), get_sso(), remove_domain() (+23 more)

### Community 19 - "Environment Variables"
Cohesion: 0.04
Nodes (61): environment, AGENTFORGE_API_URL, AGENTFORGE_EDITION, AGENTFORGE_MODULES, AGENTFORGE_SUPERADMIN_EMAILS, ALLOWED_EMAIL_DOMAINS, APP_ENV, AUTH_REQUIRED (+53 more)

### Community 20 - "Core API Tests"
Cohesion: 0.05
Nodes (50): _run_row(), _signup(), test_credentials_are_encrypted_and_never_returned(), test_event_stream_requires_access(), test_events_are_ingested_once_priced_and_streamed_with_resume(), test_legacy_single_user_mode_still_works(), test_login_is_limited_per_email_across_ips(), test_signup_login_session_and_api_keys() (+42 more)

### Community 21 - "Graph Editor Auto-Layout"
Cohesion: 0.04
Nodes (89): COLUMN_GAP, layeredLayout(), visit(), LayoutEdge, LayoutNode, ROW_GAP, AgentNode(), autoPositions() (+81 more)

### Community 22 - "Temporal Workflow Activities"
Cohesion: 0.06
Nodes (49): test_deleted_workspace_is_purged_by_retention(), checkpoint_state(), emit_events(), _filename_from(), fire_schedule_trigger(), llm_chat(), load_memory(), mcp_list_tools() (+41 more)

### Community 23 - "API Environment Config"
Cohesion: 0.03
Nodes (60): x-api-env, AGENTFORGE_EDITION, AGENTFORGE_MODULES, AGENTFORGE_SUPERADMIN_EMAILS, ALLOWED_EMAIL_DOMAINS, APP_ENV, AUTH_REQUIRED, CORS_ORIGINS (+52 more)

### Community 24 - "Agent Loop Runtime"
Cohesion: 0.07
Nodes (7): node_outputs_for_context(), AgentLoop, _error_message(), EventOutbox, _NodeFailed, _preview(), RunGraphWorkflow

### Community 25 - "Chat Memory Service"
Cohesion: 0.17
Nodes (20): ChatMessageRecord, MemorySessionRecord, clear_chat_history(), get_chat_history(), _key(), save_chat_message(), append_memory(), _check_key() (+12 more)

### Community 26 - "Auth Sessions & Tokens"
Cohesion: 0.08
Nodes (32): ApiKeyRecord, AuthTokenRecord, SessionRecord, accept_invitation_new_account(), _b64(), check_login(), cleanup_expired_sessions(), consume_token() (+24 more)

### Community 27 - "Scheduling & Booking Blocks"
Cohesion: 0.08
Nodes (29): _with_timezone_check(), check(), _busy_by_resource(), _clock(), find_slots(), free_time(), _on_grid(), parse_datetime() (+21 more)

### Community 28 - "Built-in Node Specs"
Cohesion: 0.09
Nodes (33): agent_depth(), _condition_errors(), _knowledge_base_problems(), register_builtin_nodes(), validate_agent_config(), validate_classify_config(), validate_clean_table_config(), validate_database_config() (+25 more)

### Community 29 - "Agent Blocks & Approvals UI"
Cohesion: 0.12
Nodes (33): ApprovalPage(), decide(), show(), AgentChat(), send(), AgentForm(), submit(), AgentOutput() (+25 more)

### Community 30 - "Healthcare Agent Definitions"
Cohesion: 0.26
Nodes (22): _agent(), _ai(), care_plan(), chief_of_staff_chat(), _chief_tools(), documentation(), engagement(), _fhir() (+14 more)

### Community 31 - "FHIR Configuration & Resources"
Cohesion: 0.09
Nodes (38): validate_fhir_config(), _actor(), _allergy(), _appointment(), bundle_resources(), check_id(), check_params(), check_resource_type() (+30 more)

### Community 32 - "Physician App Definition"
Cohesion: 0.06
Nodes (34): _block(), definition(), _row(), _sql(), Api, _safe_detail(), SetupError, agent_writable() (+26 more)

### Community 33 - "Hephaestus API Routes"
Cohesion: 0.07
Nodes (53): hephaestus_apply_patch(), hephaestus_edit(), hephaestus_explain(), hephaestus_fix_run(), hephaestus_generate(), hephaestus_stream(), hephaestus_suggest(), hephaestus_validate() (+45 more)

### Community 34 - "App Data Validation"
Cohesion: 0.08
Nodes (29): _action_info(), agent_info(), approvals_for(), _block_agent(), chart_data(), check_charts(), check_new_sql(), _check_object_chart() (+21 more)

### Community 35 - "Marketing Content & Run Log"
Cohesion: 0.08
Nodes (30): HOSTING, INDUSTRIES, Industry, PRODUCTS, STEPS, metadata, Welcome(), EASE (+22 more)

### Community 36 - "Auto-Generated Test Suites"
Cohesion: 0.09
Nodes (30): TestSuiteRecord, _cosine(), _answer_text(), generate_suite(), list_suites(), _mapping(), _raw_value(), report() (+22 more)

### Community 37 - "Knowledge Base Service"
Cohesion: 0.12
Nodes (34): KnowledgeBaseRecord, KnowledgePageRecord, KnowledgePageVersionRecord, agent_pages(), approve_page(), _approved_vectors(), _clean_meta(), _clean_page() (+26 more)

### Community 38 - "FHIR Client"
Cohesion: 0.10
Nodes (17): client_assertion(), FhirClient, FhirError, _headers(), _token(), bundle(), observation(), _run() (+9 more)

### Community 39 - "Product Modules Admin"
Cohesion: 0.11
Nodes (17): module_gate(), admin_modules(), my_modules(), send_test_email(), disabled_modules(), enabled_modules(), invalidate_cache(), is_allowed() (+9 more)

### Community 40 - "Ontology Service"
Cohesion: 0.11
Nodes (31): OntologyRecord, OntologyVersionRecord, stricter(), _apply(), as_name(), _check_base(), _derived(), _derived_writable() (+23 more)

### Community 41 - "Login & Password Pages"
Cohesion: 0.07
Nodes (47): ForgotPasswordForm(), submit(), ForgotPasswordPage(), EASE, LoginPage(), PasswordLoginForm(), submit(), SsoLoginForm() (+39 more)

### Community 42 - "Record Write Planning"
Cohesion: 0.13
Nodes (16): apply(), _approval(), check_expected(), _dq(), _mark(), _masked(), plan(), _rule() (+8 more)

### Community 43 - "Data Dictionary & Import UI"
Cohesion: 0.07
Nodes (44): DictionaryEditor(), save(), EXAMPLE, ADD_CHOICES, AddChoice, AddData(), ConnectForm(), makeKey() (+36 more)

### Community 44 - "Agent Node Tests"
Cohesion: 0.09
Nodes (29): agent_graph(), company_api(), final(), model(), fake_credential(), handler(), public_ok(), run() (+21 more)

### Community 45 - "Data Cleaning Blocks"
Cohesion: 0.11
Nodes (24): _all(), check_gstin(), check_rules(), clean_table(), sort_key(), _fix(), gstin_check_digit(), loose_key() (+16 more)

### Community 46 - "SSH Tunnels"
Cohesion: 0.08
Nodes (23): _check_bastion_address(), clean_ssh(), fingerprint(), generate_key_token(), open_route(), serve(), _pipe(), private_key_from_token() (+15 more)

### Community 47 - "Ontology Editor Page"
Cohesion: 0.07
Nodes (41): ActionForm(), ActionsEditor(), save(), MASKS, OntologyPage(), addType(), change(), keepMine() (+33 more)

### Community 48 - "Credentials & OAuth Routes"
Cohesion: 0.08
Nodes (32): OAuthStateRecord, _audit(), create_credential(), delete_credential(), list_credentials(), oauth_callback(), _oauth_page(), oauth_start() (+24 more)

### Community 49 - "Object Explorer & Service Errors"
Cohesion: 0.14
Nodes (28): ServiceError, parse_today(), explore(), _bucketed(), check_masked_use(), refuse(), _column(), compile_find() (+20 more)

### Community 50 - "Root Layout & Module Gating"
Cohesion: 0.07
Nodes (39): ModulesSettings(), toggle(), inter, jetbrainsMono, metadata, RootLayout(), PageGate(), AppShell() (+31 more)

### Community 51 - "Request Context & Error Handlers"
Cohesion: 0.05
Nodes (18): integrity_error_handler(), operational_error_handler(), request_context(), service_error_handler(), accept_request_id(), configure_logging(), get_current_timestamp(), JsonFormatter (+10 more)

### Community 52 - "Action Approvals & Retention"
Cohesion: 0.06
Nodes (50): ActionRequestRecord, approve(), get_request(), list_requests(), reject(), get_retention(), run_retention(), approve() (+42 more)

### Community 53 - "Role Templates & FHIR Simulator"
Cohesion: 0.03
Nodes (57): create_app(), allowed(), bundle(), deliver(), everything(), load(), read(), read_only() (+49 more)

### Community 54 - "Data Source Routes"
Cohesion: 0.11
Nodes (19): _audit(), business_concepts(), changes(), create_source(), create_store(), delete_source(), discover_source(), import_file() (+11 more)

### Community 55 - "Data Context & Assistant Guide"
Cohesion: 0.08
Nodes (42): API_URL, GraphNode, loadDataContext(), score(), Source, Table, testDatabaseNodes(), words() (+34 more)

### Community 56 - "Managed Data Stores"
Cohesion: 0.07
Nodes (27): _admin_engine(), _admin_url(), capabilities(), create_store(), duckdb_params(), _grant_default_privileges(), lock_duckdb(), open_duckdb() (+19 more)

### Community 57 - "Auth Routes"
Cohesion: 0.13
Nodes (24): enforce_limit(), _app_link(), change_password(), _client_ip(), create_key(), forgot_password(), list_keys(), login() (+16 more)

### Community 58 - "Chart & Object Blocks"
Cohesion: 0.14
Nodes (23): ChartBlock(), fmt(), label(), niceMax(), PAD, ActionForm(), submit(), label() (+15 more)

### Community 59 - "Ontology Action Tests"
Cohesion: 0.14
Nodes (19): RecordChangeRecord, _person(), referrals(), _rows(), _run(), test_a_record_changed_since_the_preview_is_not_overwritten(), test_a_second_decision_while_one_is_being_applied_is_refused(), test_actions_keep_to_the_mappings_row_filter() (+11 more)

### Community 60 - "Hephaestus Graph Assistant"
Cohesion: 0.15
Nodes (15): apply_graph_patch(), build_hephaestus_context(), _chat(), edit_graph_from_prompt(), explain_node(), _extract_json(), fix_failed_run(), generate_valid_graph() (+7 more)

### Community 61 - "Knowledge Routes"
Cohesion: 0.16
Nodes (27): add_document(), approve_document(), approve_page(), _audit(), create_kb(), create_page(), delete_document(), delete_kb() (+19 more)

### Community 62 - "Web Package Dependencies"
Cohesion: 0.07
Nodes (33): browserslist, dependencies, clsx@^2.1.1, @dnd-kit/core@^6.3.1, @dnd-kit/sortable@^10.0.0, @dnd-kit/utilities@^3.2.2, lucide-react@^1.71.0, motion@^12.43.0 (+25 more)

### Community 63 - "Email & Invitations"
Cohesion: 0.12
Nodes (18): InvitationRecord, MailError, send_email(), _send_smtp(), accept_invitation(), delete_workspace(), invitation_status(), invitation_to_dict() (+10 more)

### Community 64 - "Apps Service"
Cohesion: 0.16
Nodes (29): AppRecord, AppShareRecord, AppVersionRecord, check_agents(), normalise_theme(), app_to_dict(), create_app(), delete_app() (+21 more)

### Community 65 - "HelixDB Graph Sync"
Cohesion: 0.10
Nodes (23): _graph_loop(), GraphSyncRecord, _embed(), forget_source(), forget_workspace(), mask_print(), _nodes(), _read_rows() (+15 more)

### Community 66 - "Tool & Key Pickers"
Cohesion: 0.10
Nodes (29): AddKeyForm(), save(), DatabaseToolsButton(), DataSourceSelect(), Tool, useDataSources(), IntegrationToolPicker(), add() (+21 more)

### Community 67 - "Test Fixtures & SSRF Guard"
Cohesion: 0.08
Nodes (24): client(), _host(), _host_allowed(), resolve_llm_base_url(), _dev_flag(), fhir_url_check(), private_fhir_allowed(), refuse_dev_settings_in_production() (+16 more)

### Community 68 - "Database Models"
Cohesion: 0.10
Nodes (16): AiUsageRecord, AuditChainHead, Base, KnowledgeChunkRecord, KnowledgeDocumentRecord, PlatformSettingRecord, TestRunRecord, UserIdentityRecord (+8 more)

### Community 69 - "App Routes"
Cohesion: 0.17
Nodes (23): app_logo(), _audit(), block_action(), block_agent(), block_data(), block_types(), create_app(), delete_app() (+15 more)

### Community 70 - "Graph Routes"
Cohesion: 0.19
Nodes (23): activate(), _audit(), compiled(), create_graph(), deactivate(), delete_graph(), duplicate_graph(), get_graph() (+15 more)

### Community 71 - "Run Routes"
Cohesion: 0.10
Nodes (25): approve(), _audit(), cancel_run(), _event_stream(), export_run_trace(), get_run(), get_run_cost(), get_run_details() (+17 more)

### Community 72 - "Graph Compiler & Validation"
Cohesion: 0.08
Nodes (42): _as_dict(), compile_graph(), compute_graph_hash(), detect_cycles(), visit(), _edge_handle(), _expression_errors(), extract_end_nodes() (+34 more)

### Community 73 - "Expression Evaluator"
Cohesion: 0.05
Nodes (27): build_expression_context(), _compile(), evaluate_expression(), _Evaluator, Expression, ExpressionError, _get_member(), _guard_size() (+19 more)

### Community 74 - "Schema Discovery"
Cohesion: 0.11
Nodes (28): ai_limits(), ai_messages(), apply_ai_suggestions(), as_name(), check_against_report(), infer_links(), _json_object(), key_candidates() (+20 more)

### Community 76 - "Agent Registry Cards"
Cohesion: 0.29
Nodes (11): a2a_card(), build_card(), _clean_card(), describe_definition(), get_card(), registry(), router_candidates(), _spec() (+3 more)

### Community 77 - "AI Building Blocks"
Cohesion: 0.09
Nodes (25): build_draft_messages(), build_messages(), check_draft(), _first_json(), item_text(), normalise_categories(), _numbers(), parse_drafts() (+17 more)

### Community 78 - "Workflow Rehearsal Tests"
Cohesion: 0.17
Nodes (17): rehearse(), Practice, lab_rules(), test_an_urgent_message_gets_a_task_even_if_the_ai_does_nothing(), test_chief_of_staff_lists_authorisations_first(), test_lab_coordinator_is_idempotent(), test_lab_delivered_then_manual_run(), test_lab_loop_closes_step_by_step() (+9 more)

### Community 79 - "Tasks & Follow-ups"
Cohesion: 0.14
Nodes (16): TaskRecord, create_for_workflow(), create_task(), list_tasks(), update_task(), block_data(), _count(), require() (+8 more)

### Community 80 - "Workspace Settings & GDPR"
Cohesion: 0.11
Nodes (24): UserRecord, delete(), delete_my_account(), set_retention(), accept_invitation(), add_member(), change_role(), create_workspace() (+16 more)

### Community 82 - "Synthetic Practice Data"
Cohesion: 0.37
Nodes (11): _obs(), _p(), _patient(), _resources(), test_an_opted_out_patient_has_an_overdue_item(), test_asha_story(), test_every_observation_is_complete(), test_ravi_overdue_hba1c() (+3 more)

### Community 84 - "Sensitive Data Guard"
Cohesion: 0.10
Nodes (27): _as_id(), check_sensitive_data(), credential_has_agreement(), _sensitive_object_types(), source_is_sensitive(), _synthetic_ehr(), _walk(), _fhir_ir() (+19 more)

### Community 85 - "Data Source Tests"
Cohesion: 0.14
Nodes (26): _owner_with_source(), test_a_workflow_whose_agent_could_write_sql_cannot_be_saved(), test_company_databases_must_use_tls(), test_connect_lists_tables_and_hides_the_address(), test_only_owners_connect_and_bad_addresses_are_explained(), test_queries_are_read_only_limited_and_parameterised(), test_tls_rule_can_be_switched_off_explicitly(), test_deleted_store_is_not_found() (+18 more)

### Community 86 - "Test Suite Routes"
Cohesion: 0.23
Nodes (4): generate(), list_suites(), report(), run()

### Community 87 - "Data Store Tests"
Cohesion: 0.11
Nodes (33): drop_postgres_store(), provision_postgres(), _create(), _duck_with_table(), outside_files(), _owner(), pg_admin_url(), pg_stores() (+25 more)

### Community 88 - "Claude Chat API"
Cohesion: 0.16
Nodes (10): _chunk(), complete(), complete_sync(), _error(), openai_response(), _root(), from_claude(), is_claude_key() (+2 more)

### Community 89 - "Workspace Usage & Limits"
Cohesion: 0.09
Nodes (15): WorkspaceRecord, set_limits(), usage_summary(), workspace_limits(), check_quota(), tokens_since(), check_llm_quota(), check_run_quota() (+7 more)

### Community 90 - "Fake Claude Client"
Cohesion: 0.14
Nodes (10): fake_client(), __aenter__(), create(), get_final_message(), __init__(), maybe_fail(), _Msg, test_complete_answers_in_openai_shape() (+2 more)

### Community 91 - "Store File Imports"
Cohesion: 0.22
Nodes (17): company_db(), _duck(), _import(), _query(), test_a_far_away_excel_cell_is_refused(), test_a_parquet_row_bomb_is_refused(), test_append_and_replace(), test_connected_databases_refuse_imports() (+9 more)

### Community 92 - "Conversation Memory Storage"
Cohesion: 0.14
Nodes (13): _append(), test_internal_memory_endpoints_are_worker_only_and_validate_keys(), test_list_read_and_clear_sessions(), test_memory_sessions_respect_permissions(), test_summary_replaces_folded_messages(), estimate_tokens(), _luhn_ok(), memory_key() (+5 more)

### Community 93 - "Object Request Tests"
Cohesion: 0.12
Nodes (25): _republish(), _run(), _run_on(), test_a_masked_property_on_an_expression_is_masked(), change(), test_an_expression_over_a_masked_column_is_hidden(), test_bad_requests_are_refused(), test_contains_on_numbers_and_the_mysql_dialect() (+17 more)

### Community 94 - "Docker Network Configuration"
Cohesion: 0.09
Nodes (23): condition, depends_on, environment, image, networks, ports, restart, volumes (+15 more)

### Community 95 - "Production Settings Checks"
Cohesion: 0.18
Nodes (11): Settings, check_production_settings(), _is_local_or_plain_http(), Report, review_settings(), test_memory_url_refused_in_production(), _settings(), test_all_blockers_are_listed_at_once_and_warnings_are_soft() (+3 more)

### Community 96 - "Hephaestus Chat Client"
Cohesion: 0.11
Nodes (31): GraphEditor(), AgentGraph, AgentNode, errorFromResponse(), loadChatHistory(), Message, parseGraph(), parsePlainReply() (+23 more)

### Community 97 - "Industry Packs & Concepts"
Cohesion: 0.08
Nodes (9): packs(), describe_concepts(), describe_packs(), pack_concepts(), _company_names(), test_clinical_templates_carry_the_safety_rules(), test_every_pack_lists_real_templates_and_concepts(), test_templates_carry_no_hard_coded_limits() (+1 more)

### Community 100 - "Object Count Requests"
Cohesion: 0.18
Nodes (18): _count(), counted(), _definition(), _rows(), test_bad_counts(), test_count_bucket_on_text_dates(), test_count_bucket_only_on_dates(), test_count_by_property() (+10 more)

### Community 101 - "HIPAA Access Reports"
Cohesion: 0.19
Nodes (13): to_csv(), export_csv(), test_csv_cells_are_formula_safe_and_empty_cells_stay_empty(), test_the_report_names_agent_model_and_patients_but_never_values(), bank_db(), _clinic(), clinic_db(), _events() (+5 more)

### Community 102 - "Column Masking"
Cohesion: 0.13
Nodes (16): _as_date(), evasion_problem(), mask_rows(), mask_value(), _row_names(), _subquery_aliases(), validate_masking(), _whole_row_problem() (+8 more)

### Community 103 - "Core Schema Migrations"
Cohesion: 0.11
Nodes (6): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade()

### Community 104 - "Document Text Extraction"
Cohesion: 0.10
Nodes (26): _docx(), extract_pages(), _pdf(), test_docx_zip_bomb_fails_the_document_not_the_server(), data_url(), detect_kind(), Document, _docx() (+18 more)

### Community 105 - "Ontology Routes"
Cohesion: 0.18
Nodes (14): _audit(), export_ontology(), get_ontology(), graph_explore(), graph_status(), graph_sync_now(), ontology_versions(), propose_ontology() (+6 more)

### Community 106 - "App Graph Blocks"
Cohesion: 0.21
Nodes (16): _app(), _blocks(), _data(), graph_app(), test_a_stray_path_on_other_blocks_is_ignored(), test_graph_off_is_a_state(), test_masked_columns_stay_masked(), test_other_graph_trouble_is_a_calm_state_too() (+8 more)

### Community 107 - "Production Docker Compose"
Cohesion: 0.10
Nodes (19): HELIX_DATA_DIR, environment, image, profiles, restart, volumes, name, services (+11 more)

### Community 108 - "Hash-Chained Audit Log"
Cohesion: 0.18
Nodes (15): AuditEventRecord, _log(), test_api_key_actor_is_identified(), test_filters_pagination_and_csv_export(), test_hash_chain_detects_edits_deletions_and_truncation(), test_login_events_and_own_activity(), test_only_owners_can_read_the_workspace_log(), test_scrubbing_and_audit_failures_never_break_requests() (+7 more)

### Community 109 - "TypeScript Config"
Cohesion: 0.11
Nodes (18): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+10 more)

### Community 110 - "Deployment Environment Variables"
Cohesion: 0.06
Nodes (31): environment, AGENTFORGE_EDITION, AGENTFORGE_MODULES, AGENTFORGE_SUPERADMIN_EMAILS, ALLOWED_EMAIL_DOMAINS, ANTHROPIC_API_KEY, ANTHROPIC_MODEL, AUTH_REQUIRED (+23 more)

### Community 111 - "Docker Logging Configuration"
Cohesion: 0.13
Nodes (19): logging, restart, volumes, logging, logging, driver, options, max-file (+11 more)

### Community 112 - "HelixDB Store Tests"
Cohesion: 0.24
Nodes (16): GraphNode, _capture(), fake_post(), test_an_unreachable_server_is_unavailable(), test_delete_nodes_keeps_the_rest(), test_delete_source(), test_http_replace_edges_adds_new_before_dropping_old(), fake_post() (+8 more)

### Community 113 - "Alembic Feature Migrations"
Cohesion: 0.12
Nodes (5): upgrade(), upgrade(), upgrade(), upgrade(), upgrade()

### Community 114 - "Contact Consent Preferences"
Cohesion: 0.10
Nodes (18): ContactPreferenceRecord, check_for_workflow(), list_preferences(), record_for_workflow(), set_preference(), check(), _hashes(), list_entries() (+10 more)

### Community 115 - "HelixDB Graph Sync Tests"
Cohesion: 0.16
Nodes (19): test_connections_stay_in_the_workspace(), test_explore_marks_types_whose_key_is_masked(), demo(), demo_definition(), memory_graph(), publish(), _store(), _sync() (+11 more)

### Community 116 - "Multi-Agent Delegation Tests"
Cohesion: 0.21
Nodes (11): agent_cfg(), call(), final(), models(), run(), team_graph(), test_failing_sub_agent_is_reported_to_supervisor_not_fatal(), test_nesting_limit_is_checked_before_running() (+3 more)

### Community 117 - "Demo Recording Script"
Cohesion: 0.20
Nodes (15): api(), approveInInbox(), cap(), CHAPTERS, { chromium, request }, { email: EMAIL, password: PW }, finished(), fs (+7 more)

### Community 118 - "Graph Store Interface"
Cohesion: 0.12
Nodes (3): GraphStore, test_links_across_databases(), test_publish_syncs_nodes_edges_and_vectors()

### Community 119 - "Observability & Tracing"
Cohesion: 0.16
Nodes (15): _attrs(), build_otlp_trace(), _duration_ms(), _empty_bucket(), _events(), export_trace(), _first_output(), get_run_cost() (+7 more)

### Community 120 - "Audit Log Export"
Cohesion: 0.09
Nodes (18): access_report_csv(), export_workspace_audit(), _filters(), my_audit(), verify_global_audit(), verify_workspace_audit(), workspace_audit(), _canonical() (+10 more)

### Community 121 - "Run Observability Tests"
Cohesion: 0.24
Nodes (9): _seed_agent_run(), _seed_runs(), _t(), test_opentelemetry_trace_and_export(), test_retry_resumes_from_failed_node_on_same_version(), fake_client(), test_run_details_and_cost_breakdown(), test_run_history_filters_and_cursor_pagination() (+1 more)

### Community 122 - "Company Database Connections"
Cohesion: 0.07
Nodes (46): DataSourceRecord, decrypt_value(), _cell(), _check_host(), check_source_for_run(), _check_tls(), _clean_max_rows(), _columns_by_table() (+38 more)

### Community 123 - "Auto Test Question Suites"
Cohesion: 0.16
Nodes (18): _publish(), test_agent_setup_problems_are_reported_apart_from_wrong_answers(), refuse(), test_other_workspaces_cannot_see_or_run_a_suite(), test_questions_come_from_the_published_ontology_and_follow_priority(), test_runs_are_graded_by_code_and_privacy_leaks_fail_without_repeating_the_value(), crm_db(), fake_ai() (+10 more)

### Community 124 - "Cited Summary Blocks"
Cohesion: 0.27
Nodes (10): build_messages(), check_statements(), _numbers(), _parse(), prepare_records(), render(), _check(), test_finance_statements_true_to_their_sources_pass_and_invented_numbers_are_flagged() (+2 more)

### Community 125 - "Run History Pages"
Cohesion: 0.17
Nodes (17): duration(), FILTERS, RunHistoryPage(), describe(), EVENT_TYPES, json(), ms(), RunInspectorPage() (+9 more)

### Community 126 - "App Object Blocks"
Cohesion: 0.21
Nodes (10): _act(), app_on_objects(), _data(), _definition(), test_actions_from_blocks(), test_object_detail_with_links(), test_object_table_with_search(), test_outsiders_and_drafts() (+2 more)

### Community 127 - "Quota & Retention Tests"
Cohesion: 0.15
Nodes (18): RunEventRecord, _add_run(), _setup(), test_limits_endpoint_and_operator_overrides(), test_llm_quota_check_for_the_worker(), test_ratelimit_headers_and_fail_closed(), test_run_start_is_refused_over_quota(), _finished_run_with_events() (+10 more)

### Community 128 - "Web Build Configuration"
Cohesion: 0.15
Nodes (15): build, API_PROXY_URL, args, context, dockerfile, GROQ_API_KEY, GROQ_FALLBACK_MODELS, GROQ_MODEL (+7 more)

### Community 129 - "Migration Tests"
Cohesion: 0.21
Nodes (5): _diff(), _engine(), test_downgrade_to_base_and_back(), test_fresh_database_upgrade_matches_models_exactly(), test_real_pre_alembic_database_is_adopted_without_data_loss()

### Community 130 - "Account Management Tests"
Cohesion: 0.09
Nodes (40): code_at(), _link_token(), _login(), _me(), settings(), test_change_password_needs_the_current_one_and_ends_other_sessions(), test_forgot_password_is_neutral_single_use_and_signs_everyone_out(), test_forgot_password_is_rate_limited_per_email() (+32 more)

### Community 131 - "Config Validators"
Cohesion: 0.40
Nodes (3): _is_expression(), register_config_validator(), _validate()

### Community 132 - "Record Update Approvals"
Cohesion: 0.30
Nodes (11): _approve(), _db(), _setup(), shop_db(), test_inserts_are_never_doubled_on_retry_and_approval_can_be_waived_per_table(), test_only_listed_tables_and_columns_and_never_delete(), test_preview_approve_apply_and_history(), test_records_changed_since_the_preview_are_not_overwritten() (+3 more)

### Community 133 - "Clinic Masked Views"
Cohesion: 0.10
Nodes (10): public.lab_ord, public.lab_res, public.med_list, public.practice_settings, public.prob_list, public.providers, public.pt_demographics, public.referrals (+2 more)

### Community 134 - "CI Postgres Service"
Cohesion: 0.15
Nodes (13): env, name, runs-on, services, timeout-minutes, POSTGRES_PASSWORD, TEST_PG_ADMIN_URL, api (+5 more)

### Community 135 - "CI Workflow Steps"
Cohesion: 0.26
Nodes (13): steps, steps, NEXT_TELEMETRY_DISABLED, PGPASSWORD, steps, steps, env, name (+5 more)

### Community 136 - "Fundamentals Check Script"
Cohesion: 0.27
Nodes (14): ask_ai(), card(), clinic_sql(), code(), desk(), fail(), head_(), json_str() (+6 more)

### Community 137 - "Graph Object Search Tests"
Cohesion: 0.19
Nodes (18): _mask_patient_key(), _run(), test_connections_never_reveal_masked_keys(), test_connections_one_step_both_directions(), test_connections_refusals(), test_connections_three_steps(), test_describe_says_graph_is_on(), test_exact_word_matches_rank_above_meaning_guesses() (+10 more)

### Community 138 - "CI Pipeline Config"
Cohesion: 0.17
Nodes (11): concurrency, cancel-in-progress, group, name, runs-on, timeout-minutes, jobs, images (+3 more)

### Community 139 - "Docker Volumes"
Cohesion: 0.40
Nodes (4): volumes, helix-data, hephaestus-postgres, redis-data

### Community 140 - "Service Dependencies Config"
Cohesion: 0.17
Nodes (12): depends_on, postgres, redis, temporal, condition, condition, temporal, condition (+4 more)

### Community 141 - "Redis Healthcheck"
Cohesion: 0.21
Nodes (12): interval, retries, test, timeout, healthcheck, command, healthcheck, image (+4 more)

### Community 142 - "SSO Login Tests"
Cohesion: 0.15
Nodes (12): _add_and_verify(), dns(), sso_on(), test_connection_save_secret_hidden_and_rules(), test_domain_claim_verify_and_dns_instructions(), test_login_discovery(), discover(), test_only_owners_manage_sso() (+4 more)

### Community 143 - "App Block Validation"
Cohesion: 0.19
Nodes (11): agent_refs(), block_types(), BlockType, check_query(), check_slug(), command_center_definition(), default_definition(), _fail() (+3 more)

### Community 144 - "Web Service Config"
Cohesion: 0.22
Nodes (9): condition, api, GROQ_FALLBACK_MODELS, GROQ_MODEL, INTERNAL_API_URL, web, depends_on, environment (+1 more)

### Community 145 - "Nimbus Data Generator"
Cohesion: 0.29
Nodes (6): bank_line(), insert(), q(), receipt(), short(), voucher()

### Community 146 - "File Storage & Downloads"
Cohesion: 0.09
Nodes (29): FileRecord, download(), file_metadata(), list_files(), presigned_url(), _read_limited(), start_direct_upload(), upload() (+21 more)

### Community 147 - "Settings & Rate Limiting"
Cohesion: 0.05
Nodes (26): get_settings(), CredentialRecord, client_ip(), _is_redis_reachable(), dependency(), RedisRateLimiter, complete_upload(), signed_upload() (+18 more)

### Community 148 - "Redis Service Config"
Cohesion: 0.27
Nodes (10): interval, retries, test, timeout, healthcheck, healthcheck, image, ports (+2 more)

### Community 149 - "Postgres Environment Variables"
Cohesion: 0.20
Nodes (10): DB, DB_PORT, POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_PWD, POSTGRES_SEEDS, POSTGRES_USER, STORES_DB_PASSWORD (+2 more)

### Community 150 - "Claude Adapter"
Cohesion: 0.11
Nodes (5): chat(), RetryableClaudeError, _resp(), test_the_sdk_call_and_error_mapping(), create()

### Community 151 - "Fleet Kill Switch Tests"
Cohesion: 0.26
Nodes (8): FakeTemporal, _graph(), _runs(), test_fleet_lists_every_agent_with_health(), test_pausing_an_agent_stops_new_runs_and_cancels_running_ones(), test_runs_across_agents_newest_first(), test_workspace_kill_switch_is_for_owners_and_covers_every_agent(), _ws()

### Community 152 - "Env File Loading"
Cohesion: 0.25
Nodes (4): env_paths(), _load_env_files(), test_env_paths_in_a_shallow_container_folder(), test_env_paths_in_the_repo()

### Community 153 - "CI Cache Settings"
Cohesion: 0.22
Nodes (9): with, cache, cache-dependency-glob, cache-dependency-path, enable-cache, fetch-depth, key, node-version (+1 more)

### Community 155 - "MFA & Signed Downloads"
Cohesion: 0.09
Nodes (18): signed_download(), _stream(), check_code(), _code(), disable(), enable(), _hash(), issue_token() (+10 more)

### Community 156 - "Worker CI Job"
Cohesion: 0.25
Nodes (8): defaults, run, worker, working-directory, defaults, name, runs-on, timeout-minutes

### Community 157 - "HelixDB Service Config"
Cohesion: 0.25
Nodes (8): HELIX_DATA_DIR, environment, image, ports, profiles, restart, volumes, helixdb

### Community 158 - "Postgres Service Config"
Cohesion: 0.25
Nodes (8): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, environment, image, ports, volumes, postgres

### Community 159 - "MCP Read-Only Tools"
Cohesion: 0.30
Nodes (6): function_name(), is_read_only(), offered_tools(), validate_mcp_tool_config(), test_names_and_config(), test_only_read_only_tools_are_offered()

### Community 160 - "Fleet Routes"
Cohesion: 0.26
Nodes (10): agent_card(), agent_card_a2a(), agent_registry(), fleet(), pause_agent(), pause_all(), resume_agent(), resume_all() (+2 more)

### Community 161 - "Docker Build Args"
Cohesion: 0.38
Nodes (7): build, API_PROXY_URL, args, context, dockerfile, build, build

### Community 162 - "Service Dependencies"
Cohesion: 0.15
Nodes (14): depends_on, ports, postgres, temporal, condition, services, api, temporal (+6 more)

### Community 163 - "Permissions and Ownership"
Cohesion: 0.35
Nodes (10): _actions(), _graph(), _team(), test_every_agent_has_an_owner_and_private_agents_stay_private(), test_executive_viewer_sees_no_agents(), test_matrix_is_readable_by_members_and_editable_only_by_owners(), test_only_the_owner_can_share_publish_delete_or_transfer(), test_revoking_a_key_takes_effect_immediately() (+2 more)

### Community 164 - "Clinic Database Schema"
Cohesion: 0.22
Nodes (10): lab_ord, lab_res, med_list, practice_settings, prob_list, providers, pt_demographics, referrals (+2 more)

### Community 166 - "Nimbus Finance Schema"
Cohesion: 0.22
Nodes (10): bank_mst, bank_stmt, bill_wise, ledger_mst, party_mst, pg_payout, pg_txn, sys_config (+2 more)

### Community 167 - "Memory Session Routes"
Cohesion: 0.24
Nodes (4): clear_all_sessions(), clear_session(), get_session(), list_sessions()

### Community 168 - "Route Security Tests"
Cohesion: 0.31
Nodes (6): _fill(), _routes(), test_outsiders_get_nothing_of_another_workspace(), test_signed_out_requests_get_nothing(), test_the_lists_only_name_routes_that_exist(), victim()

### Community 169 - "Dev Startup Script"
Cohesion: 0.73
Nodes (5): fail(), say(), dev.sh script, stop_all(), wait_for()

### Community 170 - "Row Level Security Migrations"
Cohesion: 0.14
Nodes (10): downgrade(), enable_rls(), _existing_roles(), _tables(), upgrade(), upgrade(), upgrade(), upgrade() (+2 more)

### Community 171 - "Text Embeddings"
Cohesion: 0.22
Nodes (9): cosine(), embed(), _hash_embed(), _local_model(), model_name(), _normalise(), test_hash_embedder_is_deterministic_and_unit_length(), test_local_model_uses_the_configured_cache_folder() (+1 more)

### Community 173 - "Citation Verification"
Cohesion: 0.33
Nodes (4): check(), records_read(), test_citations_are_verified_or_flagged(), test_records_read_from_a_business_objects_result()

### Community 174 - "HIPAA Access Report Builder"
Cohesion: 0.33
Nodes (4): _iso(), rows(), person(), run_info()

### Community 175 - "Agent Router Tests"
Cohesion: 0.47
Nodes (7): _agent(), _candidates(), _front_desk_run(), _setup(), test_a_listed_pick_gets_a_routed_run_and_an_audit_entry(), test_candidates_are_only_published_unpaused_agents_of_the_same_workspace_with_a_purpose(), test_picks_outside_the_list_or_too_deep_are_refused()

### Community 176 - "Demo Chapter Runner"
Cohesion: 0.50
Nodes (4): DEMO_DATABASE_URL, DEMO_VIDEO_HOME, pg(), run_chapters.sh script

### Community 177 - "Core CI Job"
Cohesion: 0.40
Nodes (5): defaults, name, runs-on, timeout-minutes, core

### Community 178 - "Web CI Job"
Cohesion: 0.40
Nodes (5): web, defaults, name, runs-on, timeout-minutes

### Community 180 - "CI Secrets Job"
Cohesion: 0.50
Nodes (4): secrets, name, runs-on, timeout-minutes

### Community 181 - "CI Triggers"
Cohesion: 0.50
Nodes (4): on, pull_request, push, branches

### Community 182 - "MCP Client Session"
Cohesion: 0.15
Nodes (10): McpSession, _parse(), approved(), fake_server(), test_list_and_call_over_json_and_sse(), go(), test_server_errors_are_clear(), go() (+2 more)

### Community 183 - "Alembic Environment"
Cohesion: 0.53
Nodes (4): _run(), run_migrations_offline(), run_migrations_online(), _url()

### Community 185 - "AgentForge Service Packages"
Cohesion: 0.67
Nodes (3): agentforge-api, agentforge-core, agentforge-worker

### Community 195 - "LLM Relay Streaming"
Cohesion: 0.18
Nodes (9): assistant_llm(), relay(), relay_claude(), record(), ClaudeStream, test_a_refusal_is_said_not_left_empty(), go(), test_stream_sends_openai_chunks_then_usage_and_done() (+1 more)

### Community 196 - "Chat Webhook Handlers"
Cohesion: 0.33
Nodes (3): handle_chat_message(), handle_incoming_webhook(), _read_body()

### Community 198 - "Agent SQL Rules"
Cohesion: 0.13
Nodes (16): check_query_was_written_by_a_person(), test_a_workflow_that_gives_an_agent_a_write_tool_cannot_start(), _agent_nodes(), agent_sql_tools(), _agent_tools(), agent_write_tools(), is_ai_sql_tool(), normalise_sql() (+8 more)

### Community 205 - "Clinic Data Generator"
Cohesion: 0.38
Nodes (3): order(), result(), ts()

### Community 210 - "Worker Environment Variables"
Cohesion: 0.29
Nodes (7): AGENTFORGE_API_URL, INTERNAL_API_TOKEN, LLM_ALLOWED_HOSTS, PRIVATE_MODEL_URLS, TEMPORAL_ADDRESS, TEMPORAL_TASK_QUEUE, environment

### Community 212 - "Mailpit Docker Service"
Cohesion: 0.50
Nodes (4): image, ports, profiles, mailpit

### Community 213 - "SSH Tunnel Check"
Cohesion: 0.53
Nodes (5): fail(), json(), MSYS_NO_PATHCONV, pass(), check_ssh_tunnel.sh script

### Community 236 - "Worker Sync Serialization Tests"
Cohesion: 0.67
Nodes (3): client(), test_syncs_run_one_at_a_time_on_one_worker(), fake()

## Knowledge Gaps
- **6 isolated node(s):** `MSYS_NO_PATHCONV`, `DEMO_DATABASE_URL`, `DEMO_VIDEO_HOME`, `agentforge-api`, `agentforge-worker` (+1 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 1977 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **55 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ServiceError` connect `Object Explorer & Service Errors` to `API Auth Dependencies`, `Workspace Authorization`, `Triggers & Run Starting`, `Internal Worker API`, `Graph Versions & Sharing`, `Fleet & Run Access`, `Graph Object Search Tests`, `Integrations Catalog`, `App Block Validation`, `File Storage & Downloads`, `Settings & Rate Limiting`, `SSO Connections & Domains`, `Chat Memory Service`, `Auth Sessions & Tokens`, `MFA & Signed Downloads`, `S3 Storage Backend`, `Hephaestus API Routes`, `App Data Validation`, `Auto-Generated Test Suites`, `Knowledge Base Service`, `Product Modules Admin`, `Ontology Service`, `Record Write Planning`, `SSH Tunnels`, `Credentials & OAuth Routes`, `Request Context & Error Handlers`, `Action Approvals & Retention`, `Data Source Routes`, `Managed Data Stores`, `Auth Routes`, `Ontology Action Tests`, `Knowledge Routes`, `Email & Invitations`, `Apps Service`, `HelixDB Graph Sync`, `LLM Relay Streaming`, `Chat Webhook Handlers`, `Database Models`, `Graph Routes`, `Agent Registry Cards`, `Tasks & Follow-ups`, `Workspace Settings & GDPR`, `Sensitive Data Guard`, `Data Source Tests`, `Data Store Tests`, `Workspace Usage & Limits`, `Store File Imports`, `Object Request Tests`, `HelixDB HTTP Client`, `Object Count Requests`, `App Graph Blocks`, `App Logo Endpoint`, `Contact Consent Preferences`, `Observability & Tracing`, `Audit Log Export`, `Company Database Connections`, `Auto Test Question Suites`?**
  _High betweenness centrality (0.067) - this node is a cross-community bridge._
- **Are the 42 inferred relationships involving `ServiceError` (e.g. with `publish()` and `stale_types()`) actually correct?**
  _`ServiceError` has 42 INFERRED edges - model-reasoned connections that need verification._
- **What connects `MSYS_NO_PATHCONV`, `DEMO_DATABASE_URL`, `DEMO_VIDEO_HOME` to the rest of the system?**
  _6 weakly-connected nodes found - possible missing edges._
- **Should `Security & Team Invites` be split into smaller, more focused modules?**
  _Cohesion score 0.02690317812269032 - nodes in this community are weakly interconnected._
- **Why does `get_settings()` connect `Settings & Rate Limiting` to `API Auth Dependencies`, `Workspace Authorization`, `Triggers & Run Starting`, `Internal Worker API`, `Account Management Tests`, `App Chart Tests`, `Record Update Approvals`, `Graph Versions & Sharing`, `Fleet & Run Access`, `Graph Object Search Tests`, `Knowledge Tests & Env Config`, `Database Init & Seeding`, `SSO Login Tests`, `File Storage & Downloads`, `SSO Connections & Domains`, `Core API Tests`, `Auth Sessions & Tokens`, `MFA & Signed Downloads`, `S3 Storage Backend`, `Fleet Routes`, `Permissions and Ownership`, `Knowledge Base Service`, `Product Modules Admin`, `Ontology Service`, `Route Security Tests`, `Record Write Planning`, `Text Embeddings`, `SSH Tunnels`, `Credentials & OAuth Routes`, `Action Approvals & Retention`, `Data Source Routes`, `Alembic Environment`, `Managed Data Stores`, `Auth Routes`, `Hephaestus Graph Assistant`, `Email & Invitations`, `HelixDB Graph Sync`, `Run Routes`, `Agent Registry Cards`, `Sensitive Data Guard`, `Data Source Tests`, `Data Store Tests`, `Workspace Usage & Limits`, `Fake Claude Client`, `Store File Imports`, `Production Settings Checks`, `HIPAA Access Reports`, `Fake Provider Fixture`, `App Graph Blocks`, `Worker Sync Serialization Tests`, `HelixDB Store Tests`, `HelixDB Graph Sync Tests`, `Observability & Tracing`, `Audit Log Export`, `Run Observability Tests`, `Company Database Connections`, `Auto Test Question Suites`, `Quota & Retention Tests`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Should `Admin & Role Pages` be split into smaller, more focused modules?**
  _Cohesion score 0.048513927762228445 - nodes in this community are weakly interconnected._
- **Why does `_headers()` connect `Account Management Tests` to `Record Update Approvals`, `App Chart Tests`, `Graph Object Search Tests`, `Fleet & Run Access`, `Knowledge Tests & Env Config`, `Database Init & Seeding`, `SSO Login Tests`, `Settings & Rate Limiting`, `Core API Tests`, `Temporal Workflow Activities`, `Fleet Kill Switch Tests`, `Permissions and Ownership`, `Ontology Service`, `Route Security Tests`, `SSH Tunnels`, `Agent Router Tests`, `Ontology Action Tests`, `Data Source Tests`, `Data Store Tests`, `Store File Imports`, `Conversation Memory Storage`, `Object Request Tests`, `Object Count Requests`, `HIPAA Access Reports`, `App Graph Blocks`, `Hash-Chained Audit Log`, `HelixDB Graph Sync Tests`, `Auto Test Question Suites`, `App Object Blocks`, `Quota & Retention Tests`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._