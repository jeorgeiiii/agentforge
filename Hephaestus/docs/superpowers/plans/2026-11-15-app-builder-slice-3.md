# App builder slice 3 — themes, charts, compare — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-app themes with live preview and logo, a chart block (saved query first, then object counts), and a draft-versus-live Compare view.

**Architecture:** Themes are validated settings (`services/app_theme.py`), turned into scoped Material 3 CSS variables in the browser (`lib/app-theme.ts`); the logo is served by a new app route. The chart block is schema-driven like other blocks; its data comes through the existing block-data route, from `run_saved_query` or a new `count` request in the objects compiler, with small values replaced by "<5" on the server. The chart is an in-house SVG component. Compare renders the draft and the live version through the same `BlockRenderer`.

**Tech Stack:** FastAPI, SQLAlchemy, Next.js 15 / React 19, Material 3 CSS variables, SVG.

**Spec:** `docs/superpowers/specs/2026-11-15-app-builder-slice-3-design.md`

## Global Constraints

- Theme keys only: `primary` (`#RRGGBB`), `mode` (`light`|`dark`|`system`), `corners` (`sharp`|`default`|`round`), `density` (`comfortable`|`compact`), `logo_file_id` (file id or null). Unknown keys → 422 on save; stored themes that don't validate are normalised when read (unknown keys dropped, bad values → defaults). Empty/null theme = Aavya.
- Nothing from a theme is ever written into CSS or HTML as text; colours are applied as CSS custom properties through React `style` after hex validation.
- Logo: PNG or JPEG only, ≤ 1 MB, a ready file of the app's workspace; served by `GET /apps/{id}/logo?version=live|draft` with `Content-Security-Policy: default-src 'none'` and `X-Content-Type-Options: nosniff`; draft needs edit access, live needs view access.
- Contrast note when primary vs surface < 3:1: "Buttons may be hard to see with this colour."
- Chart: kinds `bar` | `line`; one series; ≤ 200 points (query rows) / ≤ 100 groups (objects).
- Small values: any chart value with 0 < y < 5 is returned as `{"y": null, "small": true}` and drawn labelled "<5"; 0 stays 0. Applies to both sources, on the server.
- `count` refuses a masked `group_by` (422, "'<prop>' of '<type>' is masked: it can't be grouped on."); filters follow `check_masked_use`; buckets `day` | `week` | `month` only for `date`/`datetime` properties; UTC; weeks start Monday; newest `limit` buckets kept, returned oldest first; optional `last` (1–100) bound as a parameter.
- Chart reads are audited like saved-query table reads (block, query or type, number of points; never values).
- Never stage `apps/api/uv.lock` or `apps/worker/uv.lock`; keep CRLF in `builtin_nodes.py`, `workflow.py`, `sensitive.py`. Read the dataviz skill before writing chart code.

## Review Focus

1. A saved query whose Y column is text, NULL or masked → those rows are skipped and the response says how many (`skipped`), the chart still draws. (Task 3 `test_query_chart_skips_non_numeric_y`)
2. A `group_by` property that is an expression in the mapping (not a plain column) → still groups correctly, and is refused if it mentions a masked column. (Task 4 `test_count_on_an_expression_property`)
3. A date property stored as text in DuckDB/SQLite → `bucket` works or answers 422 clearly, never 500. (Task 4 `test_count_bucket_on_text_dates`)
4. A theme whose logo file was deleted → app renders with its name, `/logo` answers 404, the editor shows "Logo missing". (Task 1 `test_logo_gone`, Task 2 tour)
5. Compare before the first publish → the button is disabled with "Publish once to compare." (Task 5 tour)

---

### Task 1: Theme validation and the logo route

**Files:**
- Create: `apps/api/app/services/app_theme.py`
- Modify: `apps/api/app/services/apps.py` (`save_draft` validates; `app_to_dict`, `live`, version dicts normalise), `apps/api/app/routes/apps.py` (logo route), `apps/api/tests/test_route_security.py` only if the sweep needs listing
- Test: `apps/api/tests/test_app_theme.py`

**Interfaces:**
- Produces:
  ```python
  DEFAULT_THEME = {"primary": "#4F46E5", "mode": None, "corners": "default", "density": "comfortable", "logo_file_id": None}
  def validate_theme(db: Session, workspace_id: int, theme: Any) -> dict | None   # strict; ServiceError 422; None for empty
  def normalise_theme(theme: Any) -> dict | None                                   # lenient, for reads
  def logo_response(db: Session, user_id: int | None, app_id: int, version: str) -> Response
  ```
  `mode: None` = follow the Hephaestus toggle (spec decision 7).
- [ ] **Step 1: Failing tests** (`test_app_theme.py`):
  - `test_valid_theme_round_trips` (save via `PUT /apps/{id}` with `theme`, `GET` returns it).
  - `test_bad_themes_are_refused` parametrised: `{"primary": "red"}`, `{"primary": "#12345"}`, `{"primary": "#123456; background:url(x)"}`, `{"mode": "neon"}`, `{"css": "x"}`, `{"logo_file_id": "<id of a file in another workspace>"}`, a PDF file, a 2 MB PNG → 422.
  - `test_stored_bad_theme_is_normalised_on_read` (write junk directly to `AppRecord.theme`, `GET` returns only valid keys).
  - `test_logo_served_to_viewers_of_live_only`: viewer gets 200 for `version=live` after publish with correct mime and `default-src 'none'`; 403/404 for `version=draft`; outsider 403/404.
  - `test_logo_gone`: delete the file → `/logo` 404; `GET /apps/{id}` still 200.
  - `test_publish_and_rollback_carry_the_theme` (theme in version 1, change draft theme, roll back → theme of version 1).
- [ ] **Step 2:** `pytest tests/test_app_theme.py` → FAIL.
- [ ] **Step 3:** Implement; the logo route reads bytes with `files.read_file_bytes`.
- [ ] **Step 4:** `pytest tests/test_app_theme.py tests/test_apps.py tests/test_route_security.py` → PASS.
- [ ] **Step 5:** Commit `feat(apps): validated themes and the app logo route`.

### Task 2: Theme in the web app — editor, preview, runtime

**Files:**
- Create: `apps/web/lib/app-theme.ts`, `apps/web/components/app-builder/theme-panel.tsx`
- Modify: `apps/web/lib/api.ts` (`AppTheme` type, `appLogoUrl(id, version)`), `apps/web/app/apps/[id]/edit/page.tsx` (Theme button, panel, canvas wrapped in themed root, autosave with draft), `apps/web/app/a/[slug]/[page]/page.tsx` (themed root, logo or name in header, toggle hidden when mode is forced), `apps/web/app/material.css` (`.app-theme`, corner and density scales)

**Interfaces:**
- Produces (`lib/app-theme.ts`):
  ```ts
  export type AppTheme = { primary?: string; mode?: "light" | "dark" | "system" | null; corners?: "sharp" | "default" | "round"; density?: "comfortable" | "compact"; logo_file_id?: string | null };
  export function themeVars(theme: AppTheme | null, dark: boolean): Record<string, string>  // only --md-* keys, values from validated hex
  export function contrast(a: string, b: string): number                                  // WCAG ratio
  export function ThemedRoot(props: { theme: AppTheme | null; children: React.ReactNode }): JSX.Element
  ```
  `themeVars` returns `--md-primary`, `--md-on-primary`, `--md-primary-container`, `--md-on-primary-container`, `--md-focus-ring`; ignores any primary not matching `/^#[0-9a-f]{6}$/i`. `ThemedRoot` adds classes `corners-<x> density-<x>` and `data-app-mode` when mode is forced.
- [ ] **Step 1:** Theme panel: colour input + hex field, 6 presets (Aavya `#4F46E5` first), segmented buttons for mode/corners/density, logo picker from Files (PNG/JPEG only; shows "Logo missing" when the file is gone), "Reset to Aavya", contrast note.
- [ ] **Step 2:** `tsc`, `next build` pass.
- [ ] **Step 3:** Tour `$HOME/tour/theme.cjs`: set a teal primary, round corners, compact, upload and pick a PNG logo → canvas changes without reload; publish; the viewer's `/a/<slug>` shows the logo and teal buttons; forced dark mode hides the toggle; contrast note appears for `#EEEEEE`; delete the logo file → runtime shows the app name; 390 px no sideways scroll; no console errors. Screenshots to `.devkit/screens/app3/`.
- [ ] **Step 4:** Commit `feat(web): app theme editor with live preview and themed runtime`.

### Task 3: Chart block from a saved query (2a)

**Files:**
- Modify: `apps/api/app/services/app_blocks.py` (block type `chart`), `apps/api/app/services/app_data.py` (`chart_data`, publish check), `apps/web/lib/api.ts`, `apps/web/components/app-blocks/block-renderer.tsx`
- Create: `apps/web/components/app-blocks/chart.tsx`
- Test: `apps/api/tests/test_app_charts.py`

**Interfaces:**
- Produces:
  - Block type `chart` (`data: "chart"`), settings schema: `title`, `kind` enum `["bar","line"]`, `source` enum `["query","objects"]`, `query_id` (x-ref query), `x` (string, column), `y` (string, column), `object_type`, `group_by`, `bucket` enum `["","day","week","month"]`, `filter_property`, `filter_value`, `last` (1–100), `limit` (1–100). Object fields are used in Task 4; `validate_definition` accepts them now.
  - `app_data.chart_data(db, user_id, app, block, version) -> tuple[dict, dict]` returning `{"points": [{"x": Any, "y": float|None, "small"?: True}], "truncated": bool, "skipped": int, "x_kind": "time"|"category", "y_label": str}` and audit details `{"app_id", "block_id", "version", "query_id" | "object_type", "points"}`.
  - `app_data.small_values(points: list[dict]) -> list[dict]` — the "<5" rule (shared with Task 4).
- [ ] **Step 1: Failing tests** (`test_app_charts.py`, a DuckDB store with `visits(department, n)` and a saved query `select department, count(*) n from visits group by 1`):
  - `test_query_chart_points`: viewer gets points in row order, `x_kind == "category"`; an `x` column of dates gives `x_kind == "time"`.
  - `test_small_values_are_hidden`: a group with n=3 → `{"y": None, "small": True}`; n=0 → 0; n=7 → 7.
  - `test_query_chart_skips_non_numeric_y`: text and NULL Y rows skipped, `skipped == 2`.
  - `test_query_chart_caps_at_200`: 250 rows → 200 points, `truncated`.
  - `test_query_chart_needs_data_view_and_is_audited`: a role without `build.data.view` → 403; one audit row with `points`, no values.
  - `test_publish_checks_chart_columns`: for a "pick a table" query, a chart whose `x` or `y` is not one of the query's chosen columns → 422 at publish. SQL-mode queries can't be checked without running them: a missing column answers 422 "The query has no column 'x'." when the chart is read.
- [ ] **Step 2:** FAIL. **Step 3:** Implement API, then `chart.tsx` (read the dataviz skill first): SVG bar and line, axes, gridlines, theme primary for the series, "<5" labels, hover/focus values, visually hidden table, "No data yet" empty state. **Step 4:** API suite, `tsc`, `next build` PASS.
- [ ] **Step 5:** Commit `feat(apps): chart block from a saved query`.

### Task 4: Chart block from an object type (2b) — the `count` request

**Files:**
- Modify: `apps/api/app/services/objects.py` (`ACTIONS` + `count`), `apps/api/app/services/app_data.py` (`chart_data` objects branch; `check_objects` covers `chart` with `source == "objects"`), `apps/core/agentforge_core/builtin_nodes.py` (description, CRLF), `apps/worker/workflow.py` (tool description, CRLF), `apps/web/components/app-blocks/schema-form.tsx` (property picker for `group_by`/`filter_property` reuses the ontology pickers)
- Test: `apps/api/tests/test_object_count.py`, additions to `test_app_charts.py`

**Interfaces:**
- Produces: request `{"action": "count", "type", "group_by", "bucket"?, "filters"?, "last"?, "limit"? (1..100, default 50)}` → `{"type", "group_by", "bucket", "groups": [{"key": Any, "count": int}], "truncated": bool, "source"}`. Groups are oldest→newest when bucketed, else by count descending. Bucket SQL per kind: Postgres/DuckDB `date_trunc('<b>', col)`, MySQL `DATE(...)`/`DATE_FORMAT`/`STR_TO_DATE` week = `DATE_SUB(DATE(col), INTERVAL WEEKDAY(col) DAY)`, SQLite `date(col)` / `date(col, 'weekday 0', '-6 days')` / `strftime('%Y-%m-01', col)`. `last` → `col >= :since` with `since` computed in Python (UTC).
- [ ] **Step 1: Failing tests** (`test_object_count.py`, demo store with referrals that have `sent_on` dates over 3 months):
  - `test_count_by_property` (status counts), `test_count_by_week_and_month` (Monday weeks, oldest first), `test_count_last_n_buckets`, `test_count_keeps_newest_when_over_limit`,
  - `test_count_refuses_masked_group_by` (exact message), `test_count_filters_follow_the_masked_rule`, `test_count_respects_row_filter`,
  - `test_count_on_an_expression_property`, `test_count_bucket_on_text_dates` (422 or correct, never 500),
  - `test_count_bucket_only_on_dates` (bucket on a text property → 422),
  - chart: `test_object_chart_points_and_small_values`, `test_publish_checks_object_charts` (unknown type/property/bucket → 422).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** API, core, worker suites PASS (`$HOME/pgtest.sh` for API; a Postgres test for `date_trunc` with `pg_stores`).
- [ ] **Step 5:** Commit `feat(objects): count by property or date bucket, and charts on object types`.

### Task 5: Compare draft and live

**Files:**
- Create: `apps/web/components/app-builder/compare.tsx`
- Modify: `apps/web/app/apps/[id]/edit/page.tsx` (Versions panel "Compare" button), `apps/web/lib/api.ts` (reuse `getLiveApp`), `apps/web/app/material.css`
- Interfaces: Compare takes `{ app, draft, draftTheme, live: {definition, theme, version}, pageId }`; renders two `ThemedRoot`s each with the page's rows through `BlockRenderer` (`version` prop `"draft"` / `"live"`); a block id present on one side only gets a "New" / "Removed" chip; under 900 px a Draft | Live toggle. Disabled with "Publish once to compare." when there is no published version.
- [ ] **Step 1:** `tsc`, `next build` pass.
- [ ] **Step 2:** Tour (extend `theme.cjs` or `compare.cjs`): change the draft (new chart, other colour) → Compare shows both with "New" on the chart; page picker switches both sides; 390 px toggle; before first publish the button is disabled with the text; no console errors.
- [ ] **Step 3:** Commit `feat(web): compare draft and live side by side`.

### Task 6: Docs and final review

- [ ] Update the project doc `claude/next-steps.md` (Done row, counts, rules: themes, "<5", count; next item).
- [ ] Final whole-slice review (fresh reviewer, read-only), fix Critical/Important with RED→GREEN tests, ledger minors, move the ledger to `.devkit/sdd/`.
