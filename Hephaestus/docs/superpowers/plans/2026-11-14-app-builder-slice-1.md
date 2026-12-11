# App builder v1, slice 1 (apps, pages, blocks, draft and publish) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Builders create apps made of pages and blocks (text, metric, table, task list), keep a draft, publish numbered versions, roll back, and share them; signed-in people open the published app at `/a/<slug>/<page>`.

**Architecture:** New `apps` / `app_versions` / `app_shares` tables and an `apps` service in the FastAPI app, reusing the agent ownership rules through one generic item-access function. Block types live in a registry module with JSON-schema settings that the web inspector draws generically. Data for blocks is fetched by the viewer, server-side, through viewer-scoped endpoints (saved read-only queries reuse `data_sources.run_query` with masking; task lists reuse `tasks.list_tasks`).

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, pytest (apps/api); Next.js 15, React 19, `@dnd-kit/core` + `@dnd-kit/sortable` (apps/web).

**Spec:** `docs/superpowers/specs/2026-11-14-app-builder-command-center-design.md` (approved 14 Nov: slice 1 only; app users need a Hephaestus login; tables pick a table by default, read-only SQL also allowed).

## Global Constraints

- Viewing an app never grants more than the viewer already has; every block's data is fetched as the viewer.
- Saved queries: a single read-only `SELECT` (use `data_sources.check_read_only_sql`), the database's `max_rows` and masking apply, each run audited as `app.query_run` with app, page, block and query ids, never row data.
- Ownership and visibility identical to agents: owner, `private` | `workspace`, shares at `view` | `edit`; only owner or super admin can share, publish, delete, transfer.
- Permission keys (module `apps`): `apps.apps.view` (viewer, editor), `apps.apps.build` (editor), `apps.apps.publish` (editor; only on apps they manage). Owners hold all.
- Grid widths allowed: 3, 4, 6, 8, 12. Unknown block types are refused on save.
- Slug: lowercase `[a-z0-9-]{2,60}`, unique per workspace. Page path: same pattern, unique per app.
- Copy: sentence case, plain words, active voice (house style); no emoji.
- Routes under `^/apps(/|$)` and `^/app-block-types$` and `^/a/` belong to module `app_builder`, which must become `available=True`.

## Review Focus

1. A table block whose saved query was hand-edited to `UPDATE ...; --` or two statements: refused at save and at run (test in Task 3).
2. A viewer whose role lacks `build.data.view`: the block answers 403 and the runtime shows "You don't have access to this", not an empty table (tests in Task 3 and Task 6).
3. Opening `/a/<slug>/<page>` for an app with no published version: 404 "This app is not published yet", not the draft (test in Task 2).
4. Two pages with the same path, or a duplicate slug in the workspace: 422 with the field named (test in Task 2).
5. Rolling back to version 1 after publishing 3 creates version 4 with version 1's content; history is never rewritten (test in Task 2).

---

### Task 1: Generic item access and the app tables

**Files:**
- Modify: `apps/api/app/services/authz.py` (generalise `graph_access`)
- Modify: `apps/api/app/models.py` (add `AppRecord`, `AppVersionRecord`, `AppShareRecord`)
- Create: `apps/api/app/migrations/versions/20261114_f7b2d5a9c1e6_apps.py` (revises `e6a1c4f8b3d5`)
- Modify: `apps/api/app/services/permissions.py` (three `apps.apps.*` keys)
- Test: `apps/api/tests/test_apps.py`

**Interfaces:**
- Produces: `item_access(db, user_id, item, share_model, view_key, edit_key) -> str | None` in authz; `graph_access(db, user_id, graph)` becomes a thin wrapper with unchanged behaviour. `app_access(db, user_id, app) -> str | None` uses keys `apps.apps.view` / `apps.apps.build`.
- `AppRecord`: id, workspace_id, name, slug, owner_id, visibility (default "workspace"), draft (JSON), theme (JSON nullable), published_version (int nullable), deleted_at, created_at, updated_at. `AppVersionRecord`: id, app_id, version, definition, theme, created_by, created_at; unique (app_id, version). `AppShareRecord`: like `GraphShareRecord` with `app_id`.

- [ ] **Step 1:** Write failing test `test_app_tables_exist_and_migration_matches_models` (the existing `tests/test_migrations.py` covers drift; add `test_owner_holds_apps_keys_and_viewer_only_views` asserting `role_has(None,"viewer","apps.apps.view")`, not `apps.apps.build`; editor has `apps.apps.build` and `apps.apps.publish`).
- [ ] **Step 2:** Run `uv run pytest tests/test_apps.py tests/test_migrations.py -q` → fails.
- [ ] **Step 3:** Implement models, migration, keys, and `item_access` (move the body of `graph_access` into it; `graph_access` passes `GraphShareRecord`, `build.agents.view`, `build.agents.edit`).
- [ ] **Step 4:** Run the whole API suite → all pass (agent sharing tests prove the refactor kept behaviour).
- [ ] **Step 5:** Commit `feat(apps): tables, generic item access, apps permission keys`.

### Task 2: Apps service and routes (create, draft, publish, rollback, share, live)

**Files:**
- Create: `apps/api/app/services/app_blocks.py`, `apps/api/app/services/apps.py`, `apps/api/app/routes/apps.py`
- Modify: `apps/api/app/main.py` (register router), `apps/api/app/services/editions.py` (`app_builder` available; route rules), `apps/api/tests/test_editions.py`
- Test: `apps/api/tests/test_apps.py`

**Interfaces:**
- `app_blocks.BLOCK_TYPES: dict[str, BlockType]`, `BlockType(type, label, description, settings_schema: dict, data: "none"|"query"|"tasks"|"count")`; v1 types `text`, `metric`, `table`, `task_list`. `validate_definition(definition: dict) -> dict` raises `ServiceError(422)` naming the first problem.
- Definition shape: `{"pages": [{"id","title","path","rows":[{"id","blocks":[{"id","type","width","config"}]}]}], "queries": [{"id","name","data_source_id","mode":"table"|"sql","table","columns","sql","limit"}]}`.
- `apps.py`: `create_app(db,u,ws,name,slug)`, `list_apps(db,u,ws)`, `get_app(db,u,id)`, `save_draft(db,u,id,definition,theme)`, `publish(db,u,id) -> AppVersionRecord`, `rollback(db,u,id,version)`, `list_versions`, `live(db,u,ws,slug) -> {app, version, definition, theme}`, `sharing_view`, `update_sharing`, `transfer`, `delete_app`.
- Routes: `GET/POST /workspaces/{ws}/apps`, `GET/PUT/DELETE /apps/{id}`, `POST /apps/{id}/publish`, `POST /apps/{id}/rollback/{version}`, `GET /apps/{id}/versions`, `GET/PUT /apps/{id}/sharing`, `POST /apps/{id}/transfer`, `GET /workspaces/{ws}/live-apps/{slug}`, `GET /app-block-types`. Audit actions `app.create|save|publish|rollback|share|transfer|delete`.

- [ ] **Step 1:** Failing tests: `test_create_save_publish_and_open_live` (draft changes invisible on live until publish); `test_rollback_creates_new_version` (publish 3 times, rollback to 1 → version 4 equals v1 content); `test_validation_rejects_bad_definitions` (unknown type, width 5, duplicate page path, duplicate slug → 422 with field named); `test_unpublished_app_is_not_live` (404 "This app is not published yet"); `test_only_owner_can_publish_share_delete` (editor on a workspace-visible app may save draft, gets 403 on publish/share/delete); `test_private_app_hidden_from_viewer`.
- [ ] **Step 2:** Run → fail.
- [ ] **Step 3:** Implement. Publishing needs manage access and `apps.apps.publish`; saving needs edit access; creating needs `apps.apps.build`.
- [ ] **Step 4:** Run full API suite → pass.
- [ ] **Step 5:** Commit `feat(apps): app service, versions and routes`.

### Task 3: Viewer-scoped block data

**Files:**
- Modify: `apps/api/app/services/apps.py`, `apps/api/app/routes/apps.py`
- Test: `apps/api/tests/test_apps.py`

**Interfaces:**
- `POST /apps/{id}/blocks/{block_id}/data` body `{"version": "live"|"draft", "params": {...}}` → `{"columns", "rows", "row_count"}` for query blocks, `{"value"}` for metric, `{"tasks": [...]}` for task_list. Draft data only for people with edit access.
- `mode: "table"` builds `SELECT <columns> FROM <table> LIMIT <limit>` with identifiers checked against the source's schema cache (no string concatenation of unchecked names). `mode: "sql"` passes through `check_read_only_sql`.
- Built-in params: `today`, `me_email`. Others come from the request and must be declared in the query.

- [ ] **Step 1:** Failing tests on an sqlite data source fixture: `test_table_block_returns_rows_for_viewer_with_masking` (masked column comes back masked for a viewer); `test_sql_block_rejects_writes` (`UPDATE x SET y=1`, `SELECT 1; DELETE FROM x`, rejected both at save and at run); `test_viewer_without_data_permission_gets_403` (revoke `build.data.view` from viewer via matrix); `test_task_list_block_uses_inbox_rules`; `test_query_runs_are_audited_without_rows`.
- [ ] **Step 2:** Run → fail.
- [ ] **Step 3:** Implement using `data_sources.run_query` (threadpool), `access_details`, `tasks.list_tasks`.
- [ ] **Step 4:** Full API suite → pass.
- [ ] **Step 5:** Commit `feat(apps): viewer-scoped data for table, metric and task blocks`.

### Task 4: Web API client, apps list and the builder shell

**Files:**
- Modify: `apps/web/lib/api.ts`, `apps/web/app/apps/page.tsx` (list replaces early-access page), `apps/web/components/app-shell.tsx` (Apps item perm `apps.apps.view`), `apps/web/lib/modules.tsx`
- Create: `apps/web/app/apps/[id]/edit/page.tsx`, `apps/web/app/apps/[id]/edit/builder.module.css`
- Modify: `apps/web/package.json` (`@dnd-kit/core`, `@dnd-kit/sortable`)

**Interfaces:**
- Types `HApp`, `AppDefinition`, `AppPage`, `AppRow`, `AppBlock`, `AppQuery`, `BlockTypeInfo`; functions `listApps`, `createApp`, `getApp`, `saveAppDraft`, `publishApp`, `rollbackApp`, `listAppVersions`, `getAppSharing`, `saveAppSharing`, `getLiveApp`, `getBlockTypes`, `getBlockData`.
- Builder layout: top bar (name, Save state, Preview, Versions, Share, Publish), left pages rail, centre canvas of rows, right inspector. Autosave 1.5 s after the last change; Ctrl/Cmd+S saves now; unsaved-changes warning on leave.

- [ ] **Step 1:** Implement list page (empty state: "No apps yet" with New app) and builder shell with pages rail (add, rename, path, reorder, delete with confirm).
- [ ] **Step 2:** `npx tsc --noEmit` → no errors.
- [ ] **Step 3:** Commit `feat(web): apps list and builder shell`.

### Task 5: Canvas, palette, schema-driven inspector, queries

**Files:**
- Create: `apps/web/components/app-blocks/block-renderer.tsx` (shared by builder and runtime), `apps/web/components/app-blocks/schema-form.tsx`, `apps/web/components/app-blocks/query-editor.tsx`
- Modify: `apps/web/app/apps/[id]/edit/page.tsx`

**Interfaces:**
- `<BlockRenderer appId block version params />` fetches `getBlockData` and renders text, metric, table (search, paging) and task list, with loading, error-with-retry and "You don't have access to this" states.
- `<SchemaForm schema value onChange />` supports string, text (Markdown), number, enum, boolean, and `x-ref: "query"` (choose a saved query).
- Query editor: database, mode (Pick a table default, or Write SQL), columns, limit, Test button showing the first 20 rows.

- [ ] **Step 1:** Implement drag and drop of rows and blocks with keyboard support; width picker 3/4/6/8/12.
- [ ] **Step 2:** `tsc` and `next build` clean.
- [ ] **Step 3:** Commit `feat(web): builder canvas, inspector and saved queries`.

### Task 6: Runtime page, publish, versions, share, and verification

**Files:**
- Create: `apps/web/app/a/[slug]/[page]/page.tsx`, `apps/web/app/a/[slug]/page.tsx` (redirect to first page)
- Modify: `apps/web/components/app-shell.tsx` (`/a/` uses its own frame), builder (Publish, Versions drawer with rollback, Share reusing `ShareDialog` generalised by a `kind` prop)
- Modify: `apps/web/components/share-dialog.tsx`
- Docs: `claude/next-steps.md`, `claude/prd-gap-review.md` (project), `apps/web/app/apps/page.tsx` copy

- [ ] **Step 1:** Runtime renders the published definition in the app's own frame (app name, page tabs, account menu); a 403 block shows "You don't have access to this"; an unpublished app shows "This app is not published yet".
- [ ] **Step 2:** Playwright tour (owner builds a Front desk app with a text block, a table on a sqlite source and a task list, publishes; viewer opens `/a/front-desk/today`; viewer with `build.data.view` revoked sees the access message). No console errors; no sideways scroll at 390 px.
- [ ] **Step 3:** API suite, core, worker, `tsc`, `next build`, gitleaks → all clean.
- [ ] **Step 4:** Commit `feat(apps): runtime page, publish, versions and sharing`; update project docs.
