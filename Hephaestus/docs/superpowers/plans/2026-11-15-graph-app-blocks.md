# Graph blocks for apps (HelixDB slice 2a) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Two App builder blocks over the HelixDB copy of the ontology: Search (by meaning) and Related (1-3 links away).

**Architecture:** Thin blocks over the existing objects requests `search` and `connections` (masking, allowed types,
stale masks and read-back already enforced there), added to `app_blocks.py` (schemas), `app_data.py` (data, publish
checks) and the web BlockRenderer, with an ordered path picker in the schema form.

**Tech Stack:** FastAPI + SQLAlchemy (API), Next.js/React (web), Playwright tour.

**Spec:** `docs/superpowers/specs/2026-11-15-graph-app-blocks-design.md`

## Global Constraints
- Data as the viewer with `build.data.view`, published ontology only, masked per property; a block may read only its
  own type and the types along its path.
- Search: one type; text 2-500 characters; limit default 20, max 50. Related: path of 1-3 links from the page
  record (`?key=`); limit default 25, max 50; rows carry their path (keys shown as their type's key is shown).
- Graph errors become block states: 503 → `{"state": "graph_off"}`, 409 → `{"state": "updating"}`; never a raw error.
- Publish check: path links connect step by step from `object_type`; `properties` belong to the end type (Related)
  or `object_type` (Search); `open_page` is a page path of this app.
- 390 px without sideways scroll; no console errors; CRLF files keep CRLF.

## Review Focus
1. HelixDB off or unreachable → the block says graph search is off; the rest of the page works. (Task 1 `test_graph_off_is_a_state`)
2. A masked property chosen as a column → shown masked (initials), never searched. (Task 1 `test_masked_columns_stay_masked`)
3. A path whose step doesn't start at the type reached so far → publish refused naming the step. (Task 1 `test_publish_checks_the_path`)
4. Related on a page with no key or an unknown key → an empty state, not an error. (Task 1 `test_related_without_a_record`)
5. One-letter or very long search text → a friendly message, not a 500. (Task 1 `test_search_text_rules`)

---

### Task 1: API - block types, data, publish checks

**Files:** Modify `apps/api/app/services/app_blocks.py`, `apps/api/app/services/app_data.py`; Test
`apps/api/tests/test_app_graph_blocks.py` (uses `demo`/`memory_graph` from `tests/test_graph_sync.py`).

**Interfaces:**
- Produces block types `object_search` {title, object_type (x-ref object_type), properties (x-ref
  object_properties), open_page, limit 1-50, placeholder} and `object_related` {title, object_type, path: array of
  link names 1-3 (x-ref "object_path"), properties (x-ref "object_path_properties"), open_page, limit 1-50}; both
  `data: "objects"`, both in `OBJECT_BLOCKS`.
- `object_block_data` options: `search` (Search text), `key` (Related record). Returns
  Search `{"type", "key", "properties", "rows", "truncated", "open_page"}` (empty rows, no request, when no text);
  Related `{"type": <end type>, "key": <end key prop>, "properties", "rows", "paths", "truncated", "open_page"}`;
  either may be `{"state": "graph_off"|"updating"|"no_record", "message": str}`.
- `path_end(definition, start, path) -> str` in app_data (raises ServiceError naming the bad step).
- [ ] Failing tests: `test_search_block_finds_by_meaning` (search "chest" on referral → R-1 first, columns limited to
  chosen properties); `test_related_two_and_three_steps` (patient P-1 via [referral_patient, referral_doctor] →
  doctors; + task_doctor → tasks; paths present); `test_graph_off_is_a_state`; `test_masked_columns_stay_masked`;
  `test_publish_checks_the_path`; `test_related_without_a_record`; `test_search_text_rules`; `test_outsider_refused`.
- [ ] Implement; run file; full API suite (pgtest); commit `feat(apps): search and related blocks over the graph`.

### Task 2: Web - blocks, pickers, tour

**Files:** Modify `apps/web/components/app-blocks/object-blocks.tsx` (render both), `schema-form.tsx` (pickers
`object_path`: up to 3 ordered selects, each listing links of the type reached so far, "+ step"/"remove";
`object_path_properties`: checks over the end type's properties), `apps/web/lib/api.ts` types; tour
`$HOME/tour/graphblocks.cjs`.
- [ ] Search: input + button (min 2 chars), results table; first column links to `open_page?key=`; states shown as
  a calm note. Related: list with "via" chips; states; truncated note.
- [ ] `tsc` clean, build, tour (builder picks a 2-step path, publishes; viewer searches and opens a record; graph off
  state; 390 px; no console errors). Commit `feat(web): search and related blocks`.

### Task 3: Medical demo

**Files:** Modify `demo/medical_office/app_definition.py`, `demo/tests/test_setup.py`, `demo/video/stack.py`
(`HELIX_URL=memory://` for the one-process stack).
- [ ] Patients page: Search block on patient (name, birth_date; opens the patient record). Patient record: Related
  "Lab follow-ups" isn't graph-worthy (one step, already shown) → add Related on the Messages flow is not keyed;
  ruling at execution: put Related "Referrals of this patient's messages" only if a 2-step path exists, else a
  1-step Related "Everything linked: referrals" is skipped and only Search is added.
- [ ] Test: setup publishes the app with the Search block; its data call returns a state or rows. Commit.

### Task 4: Docs and final review
- [ ] Update project doc `claude/next-steps.md`; whole-branch review (fresh reviewer); fixes RED→GREEN; ledger.
