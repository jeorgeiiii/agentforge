# Ontology slice 3b: object blocks in apps, and actions — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** apps are built on business objects instead of saved queries — a table of referrals, a patient's page with their appointments, a "Close referral" button — and changes go through actions the owner defined, at once or after approval.

**Architecture:** actions live on object types in the ontology (`types[t].actions`). An action is `update` (one record by key) or `create`, with fixed values and inputs the person fills. Running one reuses the Update records engine (`data_writes`): preview before → after, one transaction, change history, idempotency. Its core is split out of `apply` so it no longer needs a workflow run. Approval-needing actions become an **action request** (pending, with the preview) and a task in the Inbox; an approver applies it after the records are re-checked against the preview. Three new app blocks read through `objects.run_request` as the viewer (masked per property) and call actions through app routes.

**Tech stack:** FastAPI, SQLAlchemy, Alembic; agentforge_core; Next.js 15.

**Spec:** `docs/superpowers/specs/2026-11-15-data-stores-knowledge-ontology-design.md` (part 3; decisions 7–9).

## Global constraints

- Action names `[a-z][a-z0-9_]{0,62}`, at most 20 per type. `kind`: `update` | `create`. `set`: property → fixed value (text, number, boolean or null). `inputs`: properties the person fills (`required` flag each). `approval`: true | false (default true). `label`, `confirm` text. Properties in `set` or `inputs` must be mapped to plain columns; the key cannot be set.
- Where actions write: the type's first live mapping. Store: always writable (publishing adds the `writable` rules for action columns). Company database: needs its write login and the table and columns in the dictionary's `writable` (publish warns otherwise; running refuses).
- Permission keys: `apps.actions.run` (viewer and editor by default) to run an action from an app; `apps.actions.approve` (owner by default) to approve or reject requests. Running also needs access to the app (published version only).
- Values from people are validated against the property type (`number`, `date`, `datetime`, `boolean`, `text` ≤ 4000 characters, `id`); unknown fields refused.
- An approval request keeps the preview; applying refuses if a record changed since (409), as Update records does. A request is applied once (idempotency key `action:<request id>`).
- Every action run, request, approval and rejection is audited; masked columns stay masked in the change history.
- Object blocks show the published ontology only, masked per property; the detail page reads its key from the page address (`?key=`).
- Every new route joins the route-security sweep.

## Review focus

1. A person without `apps.actions.run`, without access to the app, or on a draft-only action, running it anyway (including an action added to a block's config but not in the published ontology).
2. An input that sets the key, a property not in `inputs`, a fixed `set` value, or a column outside `writable`.
3. Approving a request whose record changed since the preview; approving twice; approving your own request (allowed only if the approver role has it); a request for a type whose mapping was deleted.
4. An `update` action whose key matches 0 or 2 rows; a `create` on a table with database defaults.
5. Object blocks reading a type or link outside the block's config; the detail page given another workspace's key format or an injection in `?key=`.

---

### Task 1: Actions in the ontology

**Files:** modify `apps/core/agentforge_core/ontology.py`, `apps/core/tests/test_ontology.py`, `apps/api/app/services/ontology.py` (publish adds store `writable` rules; warnings for company databases), `apps/api/tests/test_ontology.py`.

**Interfaces — produces:** `validate_ontology` accepts and checks `types[t].actions`; `action_columns(entry, mapping, action) -> dict[property, column]`.

- [ ] Core tests: valid actions pass; bad name, unknown kind, `set`/`inputs` naming an unknown or unmapped-as-expression property, setting the key, more than 20 → `ValueError`.
- [ ] API tests: publishing an action on a store adds `writable` for its table and columns (key = the key property's column; `approval` true so workflows still need approval); on a company database without a write login or writable rule → warning, publish still succeeds.
- [ ] RED, implement, GREEN, commit.

### Task 2: Running actions, requests and approvals

**Files:** modify `apps/api/app/services/data_writes.py` (split `write_changes` out of `apply`), `apps/api/app/models.py`, migration `…_action_requests.py`, `apps/api/app/services/permissions.py`; create `apps/api/app/services/actions.py`, `apps/api/app/routes/actions.py`, `apps/api/tests/test_actions.py`.

**Interfaces — produces:**
- `write_changes(db, record, proposal, *, idempotency_prefix, approved_by, run_id=None, expected=None) -> dict` (used by `apply` unchanged in behaviour, and by actions).
- `ActionRequestRecord(id, workspace_id, app_id?, object_type, action, key, values JSON, preview JSON, status pending|applied|rejected|failed, requested_by, decided_by, decided_at, error, task_id, created_at)`.
- `actions.preview(db, workspace_id, type, action, key, inputs) -> dict` (problems listed).
- `actions.run(db, user_id, workspace_id, type, action, key, inputs, *, app_id) -> {status: "applied"|"pending", …}`: at once when `approval` is false, else creates the request and an Inbox task ("Approve: <label> for <type> <key>", assignee "Approvers", data with the request id).
- `POST /action-requests/{id}/approve`, `POST /action-requests/{id}/reject` `{reason}`, `GET /workspaces/{ws}/action-requests?status=`.
- Keys `apps.actions.run`, `apps.actions.approve`.

- [ ] Tests (DuckDB and PostgreSQL stores, and a SQLite company database with a write login): update at once; create at once; approval → pending request and task, approve applies and closes the task, reject leaves data alone; record changed since preview → 409 and nothing written; approve twice → no second write; key matching 0 rows → refused; input setting the key or an unlisted property → 422; company table not writable → 422; permissions (viewer runs, editor cannot approve, outsider 404); audit entries; `apply` (workflows) still passes its existing tests.
- [ ] RED, implement, GREEN, suites, commit.

### Task 3: Object blocks in apps

**Files:** modify `apps/api/app/services/app_blocks.py`, `apps/api/app/services/app_data.py`, `apps/api/app/routes/apps.py`; tests `apps/api/tests/test_app_objects.py`.

**Interfaces — produces:**
- Blocks `object_table` {type, properties[], filters (fixed), searchable, page_size, open_page?, row_actions[]}, `object_detail` {type, properties[], links[] (each a link name shown as a list), actions[]}, `object_form` {type, action, title, submit_label}.
- `block_data` for them: `object_table` → `find` (search becomes `contains` on the shown text properties); `object_detail` → `get` with `key` from the request plus `related` for each link; allowed types = the block's type and its links' other ends.
- `POST /apps/{id}/blocks/{block}/action` `{action, key?, inputs}` → `actions.run` with `app_id` (only actions named in the block config, published app only, `apps.actions.run`), rate-limited 20/min per person.
- Publish checks: types, properties, links and actions exist in the published ontology.

- [ ] Tests: table rows masked; search; detail with links; key injection harmless; a type outside the block refused; action not in the block → 403; draft app → refused for viewers; publish refuses unknown type or action.
- [ ] RED, implement, GREEN, suites, commit.

### Task 4: Ontology into a knowledge base

**Files:** modify `apps/api/app/services/knowledge.py`, `apps/api/app/routes/knowledge.py`; test in `apps/api/tests/test_knowledge.py`.
- `POST /knowledge/{kb}/import-ontology` (knowledge edit + ontology view) imports the published ontology's OKF pages as drafts. Test, commit.

### Task 5: Web

**Files:** `apps/web/app/ontology/page.tsx` (actions editor per type), `apps/web/components/app-blocks/*` (three renderers + settings via schema), `apps/web/app/inbox` or task view (approve / reject with the preview), `apps/web/lib/api.ts`, Knowledge page (Import the ontology).
- `tsc`, `next build`; Playwright tour on a DuckDB store: define "Close referral" (approval) and "Add note" (at once), build an app with a referrals table, a referral detail and a form, publish; as a viewer run "Add note" (applied), run "Close referral" (pending), approve as owner from the Inbox (applied, history shows before → after); 390 px; no console errors. Commit.

### Task 6: Docs and final review
