# App builder v1, slice 2 (agents inside apps) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** People run published agents from inside apps: an agent form block (fields from the agent card's inputs), an agent chat block, and a row action on tables that runs an agent with the row.

**Architecture:** Two new block types and one table setting, validated by the block registry. Three viewer-scoped endpoints under `/apps/{id}/blocks/{block_id}/` describe the agent, start a run of its **published** version (`trigger_kind="app"`, `started_by` recorded) and read that run back; people only read runs they started from that block. The web BlockRenderer gains a form, a chat panel and a row-action side panel that poll the run.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, pytest; Next.js 15, React 19.

**Spec:** `docs/superpowers/specs/2026-11-14-app-builder-command-center-design.md` (slice 2: "agent form and agent chat blocks, row actions that run an agent").

## Global Constraints

- Viewing an app never grants more than the viewer already has: running an agent from an app needs app view access (edit for the draft), the new key `apps.agents.run` (viewer and editor by default), and view access to the agent itself (`graph_access` not None). Paused agents, quotas and sensitive-data rules apply as for any run (`runs.start_run`).
- Apps always run the agent's **published** version; an unpublished agent gives 409 "Publish the agent first".
- A person reads back only runs they started from that block (`runs.started_by`), never other people's.
- Audit: `app.agent_run` with app, block, agent and run ids; never the input values.
- Publish refuses an agent block whose agent is missing, in another workspace or not published.
- Chat blocks need an agent whose published version has a chat trigger; input is `{"message", "session_id"}` exactly like the published chat link.

## Review Focus

1. A viewer who cannot see a private agent opens an app with that agent's form: the block says "You don't have access to this", and starting a run answers 403/404 (test in Task 2).
2. Someone guesses another person's run id on the read endpoint: 404 (test in Task 2).
3. The agent is unpublished after the app was published: the block explains, starting a run answers 409 (test in Task 2).
4. The agent is paused (kill switch): starting a run answers 423 and the form shows why (test in Task 2).
5. A row action on a masked table sends the masked values, never the real ones (test in Task 2).

---

### Task 1: Block types, run ownership column, publish checks

**Files:** Modify `apps/api/app/services/app_blocks.py`, `apps/api/app/services/apps.py`, `apps/api/app/models.py`, `apps/api/app/services/permissions.py`; Create migration `20261114_a8c3e6b0d2f7_app_runs.py` (revises `f7b2d5a9c1e6`); Test `apps/api/tests/test_apps.py`.

**Interfaces:** Produces block types `agent_form` (`title`, `agent_id` with `"x-ref": "agent"` required, `submit_label`, `show_output` boolean) and `agent_chat` (`title`, `agent_id` x-ref agent required, `placeholder`); table gains optional `row_action_agent_id` (x-ref agent) and `row_action_label`. `RunRecord.started_by: int | None`. `app_data.check_agents(db, workspace_id, definition, complete)` — on save every referenced agent must be in the workspace; on publish also published (and, for chat, have a chat trigger).

- [ ] Failing tests `test_agent_blocks_validate_and_publish_needs_a_published_agent`, `test_permission_key_apps_agents_run`.
- [ ] Implement; full suite green; commit.

### Task 2: Run an agent from a block

**Files:** Modify `apps/api/app/services/app_data.py`, `apps/api/app/routes/apps.py`, `apps/api/app/services/runs.py` (accept `started_by`); Test `apps/api/tests/test_apps.py`.

**Interfaces:**
- `GET /apps/{id}/blocks/{block_id}/agent?version=live|draft` → `{"agent": {"id","name","published_version"}, "inputs": [str], "chat": bool}`; agent for a table means its row action.
- `POST /apps/{id}/blocks/{block_id}/runs` body `{"version", "input": {...}}` → `{"run_id", "status"}`; for chat blocks the body is `{"version", "message", "session_id"}`.
- `GET /apps/{id}/blocks/{block_id}/runs/{run_id}` → `{"run_id","status","output","error"}`.
- Rate limit 60/min on starting runs.

- [ ] Failing tests: `test_form_block_runs_the_published_agent_as_the_viewer` (Temporal faked like tests/test_fleet.py), `test_private_agent_is_refused_in_an_app`, `test_runs_are_readable_only_by_who_started_them`, `test_unpublished_or_paused_agent_is_explained`, `test_row_action_sends_masked_values`, `test_agent_runs_are_audited_without_inputs`.
- [ ] Implement; full suite green; commit.

### Task 3: Web blocks and the builder

**Files:** Modify `apps/web/lib/api.ts`, `apps/web/components/app-blocks/block-renderer.tsx`, `apps/web/components/app-blocks/schema-form.tsx` (`x-ref: "agent"` lists published agents), `apps/web/app/apps/[id]/edit/page.tsx` (pass agents; default widths), `apps/web/app/material.css`.

- [ ] Agent form: one field per input (text), submit, then status ("Running…", "Waiting for approval: someone approves it in the Inbox", "Done", "Failed: reason") and the output (text if a string or a `message`/`reply`/`text` field, otherwise a key-value list). Agent chat: message list, input, Enter to send, session id kept per block in memory. Row action: a button per row opens a side panel that runs the agent with the row and shows the result.
- [ ] `tsc` and `next build` clean; Playwright tour: owner adds a form block for a published agent, publishes, a viewer runs it and sees the result (worker faked by completing the run row from the test script); 390 px no sideways scroll; no console errors.
- [ ] Commit; update `claude/next-steps.md`.
