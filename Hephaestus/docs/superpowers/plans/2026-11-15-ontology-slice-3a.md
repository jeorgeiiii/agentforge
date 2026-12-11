# Ontology slice 3a: object types, links and the Objects block — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a workspace defines its business once (patient, appointment, referral …): object types with properties, the links between them, and where each lives in its databases and stores. Agents then ask by name ("open referrals for this patient") instead of writing SQL.

**Architecture:** one ontology per workspace, a JSON definition with a draft and versioned published copies (the apps pattern). A pure validator in `agentforge_core/ontology.py` checks it. **Publishing writes each mapped database's dictionary `concepts`**, so every reader that uses concepts today (the Database block's `describe_tables`, the access log's people columns) keeps working unchanged; the dictionary editor shows concepts read-only. A compiler turns an object request (find / get / related) into one parameterised read-only SELECT on the mapped table, run through `run_query`, so masking, row limits and audit apply as today. Property masking rules from the ontology are merged into the mapped database's masking on publish.

**Tech stack:** FastAPI, SQLAlchemy, Alembic; agentforge_core; Temporal worker; Next.js 15.

**Spec:** `docs/superpowers/specs/2026-11-15-data-stores-knowledge-ontology-design.md` (part 3; decisions 4–6).

## Global constraints

- Permission keys: `build.ontology.view` (viewer and up), `build.ontology.edit` (owners by default; publishing and rolling back included).
- Names: object types, properties and links are `[a-z][a-z0-9_]{0,62}`; labels are free text up to 200 characters.
- Property types: `text`, `number`, `date`, `datetime`, `boolean`, `id`. A property may carry `mask` (one of the existing masking kinds) and `sensitive: true`.
- A mapping puts an object type in one data source: `{data_source_id, table, columns: {property: column or expression}, where?, notes?}`; at most one mapping per data source per type. Column expressions are written by owners only, as in the dictionary today.
- A link is `{name, from, to, via}`: `via` is a property of `from` holding `to`'s key (many-to-one); the reverse direction is answered from the same link.
- The Objects block names the object types it may use in its config (`types`, fixed when building); the sensitive-data check uses their mapped databases. The AI fills only the request.
- Requests: `find` (type, filters, order, limit ≤ the source's max_rows), `get` (type, key), `related` (type, key, link). Filter operators: `=`, `!=`, `<`, `<=`, `>`, `>=`, `contains`, `in`, `is_null`. Property names are checked against the ontology; values are always bound parameters.
- Every new route joins the route-security sweep; `AUTH_REQUIRED` stays true in deployments.

## Review focus

1. A filter, order or property name crafted to inject SQL (`"name; drop"`, `"1=1 --"`, quotes in values, `in` with 10,000 values): refused or bound, never pasted.
2. An Objects block reaching a type it was not built with, a type mapped to another workspace's database, or a sensitive database without a covered AI key.
3. Publishing an ontology whose mapping points at a missing table or column: published with warnings, and requests on it fail with a clear message, never a 500.
4. Upgrade with existing dictionaries: every concept mapping lands in the ontology, nothing is lost, and a dictionary save cannot silently overwrite ontology-owned concepts.
5. Two people editing the draft; publishing an older draft; rolling back to a version whose data source was since deleted.

---

### Task 1: Ontology model, validator and seed

**Files:** create `apps/core/agentforge_core/ontology.py`, `apps/core/tests/test_ontology.py`; modify `apps/api/app/models.py`, `apps/api/app/services/permissions.py`; create migration `apps/api/app/migrations/versions/20261115_e3a7c0f4b6d2_ontology.py`.

**Interfaces — produces:**
- `validate_ontology(definition: dict, *, complete: bool) -> tuple[dict, list[str]]` (cleaned definition, warnings; raises `ValueError` with one clear message). `complete=True` (publish) also needs every link's ends and `via` to exist and every type to have a key property.
- `seed_from_concepts() -> dict`: the 38 business concepts as object types (fields → properties, `about` → description, first `id` field as key) plus links inferred where a field is named after another concept (`appointment.patient → patient`).
- `OntologyRecord(workspace_id unique, draft JSON, published_version int|None, updated_by, updated_at)`, `OntologyVersionRecord(ontology_id, version, definition JSON, created_by, created_at)`.
- Permission keys above.
- Migration: tables, then for each workspace with dictionaries holding `concepts`, an ontology seeded from concepts plus those mappings, published as version 1. Dictionaries keep their `concepts` (they are what publishing would write).

- [ ] Core tests: valid seed passes `complete=True`; bad names, unknown property types, duplicate mapping per source, link to a missing type, `via` not a property → `ValueError` naming the problem.
- [ ] API test `test_upgrade_copies_dictionary_concepts`: a source with `concepts: {patient: {table: pts, columns: {id: mrn}}}` → after `ontology.ensure_for_workspace` the published ontology maps `patient` to that source, table and column.
- [ ] RED, implement, GREEN, suites, commit.

### Task 2: Draft, publish, versions and the dictionary view

**Files:** create `apps/api/app/services/ontology.py`, `apps/api/app/routes/ontology.py`, `apps/api/tests/test_ontology.py`; modify `apps/api/app/services/data_sources.py` (`update_source`), `apps/api/app/main.py`, `apps/api/app/services/editions.py`.

**Interfaces — produces:**
- `GET /workspaces/{ws}/ontology` → `{draft, published_version, published, warnings}` (view); `PUT …/ontology` `{draft, base_updated_at}` (edit; 409 when someone saved in between); `POST …/ontology/publish` `{version_of_draft: base_updated_at}`; `GET …/ontology/versions`; `POST …/ontology/rollback/{version}` (makes a new version).
- `publish(...)`: validates complete, checks every mapped data source belongs to the workspace and is not deleted (else 422 naming it), writes each mapped source's `dictionary.concepts` (types mapped elsewhere removed) and merges property masks into `dictionary.masking`; warnings for missing tables/columns (from `schema_cache`).
- `update_source`: a dictionary save keeps the ontology's `concepts` (incoming `concepts` ignored, warning returned).
- Audit: `ontology.save`, `ontology.publish`, `ontology.rollback`.

- [ ] Tests: viewer reads, editor 403 on save, owner publishes; publish writes the source's concepts and masking; stale save → 409; publish with another workspace's source → 422; rollback creates a new version and rewrites concepts; dictionary save cannot change concepts; outsider sweep passes.
- [ ] RED, implement, GREEN, suites, commit.

### Task 3: The object request compiler

**Files:** create `apps/api/app/services/objects.py`, `apps/api/tests/test_objects.py`; modify `apps/api/app/routes/ontology.py` (internal route).

**Interfaces — produces:**
- `compile_request(ontology: dict, request: dict, allowed_types: list[str]) -> tuple[int, str, dict]` → (data_source_id, SQL, params).
- `run_request(db, workspace_id, request, allowed_types, *, workflow_id) -> dict` → `{type, rows (property names, masked), row_count, truncated, source}`; `related` runs two requests (the key, then the other side) and answers with the other type's rows.
- `POST /internal/ontology/objects?workflow_id=` `{request, types}` (internal token; run's workspace).
- `POST /workspaces/{ws}/ontology/try` `{request}` for the editor's "Try it" (needs `build.data.write`, masked unless the dictionary allows the role).

- [ ] Tests on a SQLite company database: find with each operator; get by key; related both directions; unknown property → 422; injection attempts in property, order and values → 422 or harmless; type not in `types` → 403; type mapped in no database → 422 with its name; masking applied; `in` capped at 500 values; limit capped at the source's `max_rows`.
- [ ] RED, implement, GREEN, suites, commit.

### Task 4: The Objects block for workflows and agents

**Files:** modify `apps/core/agentforge_core/builtin_nodes.py` (CRLF file: keep CRLF), `apps/worker/activities.py`, `apps/worker/workflow.py` (CRLF), `apps/api/app/services/sensitive.py`, `apps/api/app/services/registry.py`; tests in `apps/worker/tests/test_objects_node.py`, `apps/core/tests`, `apps/api/tests/test_ontology.py`.

**Interfaces — produces:**
- Node type `objects` (category data): config `types: list[str]` (required, fixed), `request` (expression or object; as an agent tool the AI writes it), `limit`.
- Agent tool: parameters `{action, type, filters, key, link, order, limit}` with `type` an enum of the configured types; description lists the types, their properties and links from the published ontology (fetched at run start through the internal API).
- Sensitive check: an Objects node counts as reading every database its `types` are mapped to.
- Agent card `data_scope`: `{"kind": "objects", "name": <type>, "access": "read"}` per type.

- [ ] Tests: block returns rows through the internal API (fake); tool parameters and description; non-list `types` refused at save; sensitive database through an Objects node needs a covered key; card lists the types.
- [ ] RED, implement, GREEN, suites (core, worker, api), commit.

### Task 5: Ontology as OKF

**Files:** modify `apps/api/app/services/ontology.py`, `apps/api/app/routes/ontology.py`; test in `apps/api/tests/test_ontology.py`.

- `GET /workspaces/{ws}/ontology/export.okf.zip`: one page per object type (`type: object_type`, title, properties table, links, where it lives by database name — never addresses), plus `index.md`; the published version only. An "Import into a knowledge base" option is slice 3b.
- [ ] Test: export holds one page per type with its properties and links, no connection details. RED, GREEN, commit.

### Task 6: Build › Ontology

**Files:** create `apps/web/app/ontology/page.tsx` (+ components under `apps/web/components/ontology/`), modify `apps/web/lib/api.ts`, `apps/web/components/app-shell.tsx`, `apps/web/lib/modules.tsx`, `apps/web/app/data/dictionary-editor.tsx` (concepts read-only with a link), `apps/web/app/material.css`.

- Object types list (search, add from the standard concepts or blank); a type's page: label, description, key, properties (name, type, sensitive, mask), mappings per database (table and column pickers from the schema, where, notes, warnings), links; "Try it" (find with filters) for editors; Save draft, Publish (owners), Versions with roll back; unsaved-changes warning.
- `tsc`, `next build`; Playwright tour: open the seeded ontology, map `patient` and `appointment` to a SQLite clinic database, add the link, publish, "Try it" shows masked rows, the Company data page shows the concepts read-only; 390 px; no console errors. Commit.

### Task 7: Docs and final review

- `claude/next-steps.md` (project doc); the ledger; final whole-slice review.
