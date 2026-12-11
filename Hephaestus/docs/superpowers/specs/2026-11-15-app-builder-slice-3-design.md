# App builder slice 3: themes, charts and draft-versus-live (design)

_Status: ready for approval · 15 Nov 2026 · owner: Vaibhav · slice 3 of `2026-11-14-app-builder-command-center-design.md`
(PRD A-02, A-06, A-07)_

## Why

Apps built in Hephaestus (the medical office's Front desk app first) all look like Hephaestus: same colours, no
clinic logo, one density. The approved App builder spec promised a theme per app (A-06), a chart block, and a way to
compare the draft with what people see before publishing (A-07). The ontology (slices 3a/3b) now exists, so charts can
count business objects without SQL — Vaibhav asked for both chart sources, one after the other.

**Success:** an owner gives the Front desk app the clinic's colour and logo in the builder and sees the preview change
as they edit; adds a "Referrals per week" chart from the `referral` object type and a "Visits by department" chart
from a saved query; opens Versions › Compare to see draft and live side by side before publishing; the front desk sees
the published app in the clinic's theme. Masking and permissions are exactly as for tables.

## Goals

1. **Theme editor** in the builder's top bar (Theme): primary colour, mode (light / dark / system), corners (sharp /
   default / round), density (comfortable / compact), logo from Files. Live preview in the canvas while editing.
   Draft theme saved with the draft; published with the version; rolled back with it (storage already exists).
2. **Chart block**, bar or line, one series:
   - **2a. From a saved query** (first): pick the column for the X axis and the one for the Y axis.
   - **2b. From an object type** (second): count records, grouped by a property; for a date/datetime property, by
     day, week or month; optional filters.
3. **Compare** in the Versions panel: the same page as draft and as live, side by side, both rendered by the real
   `BlockRenderer`.

## Non-goals

- Fonts, custom CSS, per-block colours, more than one series, pie/area/stacked charts, chart drill-down.
- Public apps; theming Hephaestus itself (the Aavya theme stays for the product).
- Sums/averages over object types (count only in this slice).

## Anti-goals

- **A theme that can inject code or styles.** Only fixed keys with validated values are stored; nothing in a theme
  is ever pasted into CSS or HTML as text.
- **Unreadable apps.** A colour with poor contrast is warned about in the editor; text on the primary colour is chosen
  for contrast automatically.
- **A chart that leaks what a table wouldn't.** Same permission (`build.data.view` for saved queries; the published
  ontology's rules for objects) and the same masking; no grouping on a masked property; small groups are not shown
  as exact numbers (decision 1 below).
- **Changing Aavya's logo or colours.** The product chrome keeps the Aavya brand; only the app's own area is themed.

## Constraints

- Existing: `apps.theme` / `app_versions.theme` JSON columns (unvalidated today), `GET /apps/{id}` (draft + theme),
  `live-apps/{slug}` (published + theme), block data via `POST /apps/{id}/blocks/{block}/data`, saved queries via
  `app_data.run_saved_query` (viewer's masking, needs `build.data.view`), objects via `objects.run_request` (masks,
  `check_masked_use`, row filter), block settings drawn from JSON schema in `app_blocks.py`.
- Web: Next.js 15, Material 3 CSS variables (`--md-*` in `material.css`) for light and dark; no chart library today.
- Limits: chart ≤ 200 points (query) / ≤ 100 groups (objects); logo ≤ 1 MB, PNG or JPEG.

## Decisions after the builder check

1. **Small groups (Vaibhav, 15 Nov):** a chart value greater than 0 and below 5 is sent and shown as "<5", never as
   the number, for object charts and saved-query charts alike (a small count can identify a patient). The server
   replaces the value (`{"y": null, "small": true}`); the chart draws a short marker bar or point labelled "<5".
   Zero stays 0.
2. **Saved-query charts plot rows as they come** (Claude's call): the query does the grouping (`GROUP BY` in SQL);
   one point per row, first 200 rows; "points" means rows. Masked columns arrive masked, exactly as in a table.
3. **Newest buckets win** (Claude's call): `count` with a bucket orders newest first, keeps `limit` buckets, then
   returns them oldest to newest; an optional `last` (1–100) keeps only the last N days/weeks/months, computed in
   Python and bound as a parameter.
4. **Filters in the builder** (Claude's call): one optional equality filter (`filter_property`, `filter_value`) in the
   chart's settings, so the schema-drawn form needs no new field type; the agent tool's `count` takes the full
   `filters` list.
5. **Time** (Claude's call): buckets in UTC; weeks start on Monday. A per-workspace time zone is a later item.
6. **Audit** (Claude's call): both chart kinds are audited like saved-query table reads (block, type or query, number
   of points; no values). Object tables stay as they are.
7. **Old themes and unset mode** (Claude's call): stored themes that don't validate are normalised when read (unknown
   keys dropped, bad values replaced by defaults); saves are validated strictly. An unset mode follows the Hephaestus
   light/dark toggle; `system` follows the device.

## Approaches considered

**Applying a theme**
- **Stored settings, colours derived in the browser, applied as CSS variables on the app's root element (chosen).**
  Safe (no stored CSS), scoped to the app, works in builder preview and runtime alike.
- Server-generated CSS per app: easier caching, but CSS-injection risk and a second rendering path. Rejected.
- Full Material tonal palette via Google's material-color-utilities: more faithful tones, but a new dependency;
  a small derivation (mix with white/black for containers, contrast choice for on-colours) is enough. Rejected for now.

**Charts**
- **Own SVG component (chosen):** bar and line only; follows the dataviz skill (palette, axes, labels, accessibility).
- A chart library (Recharts etc.): more features we don't need; bundle and licence to manage. Rejected.

**Object counts**
- **A new `count` request in the objects compiler (chosen):** one parameterised `SELECT <group>, COUNT(*) … GROUP BY`
  with the mapping's row filter, compiled from validated names only.
- Counting in Python after a `find`: capped by row limits, wrong totals. Rejected.

## The design

### Theme

- **Shape** (validated on save; unknown keys refused with 422):
  `{"primary": "#RRGGBB", "mode": "light"|"dark"|"system", "corners": "sharp"|"default"|"round",
  "density": "comfortable"|"compact", "logo_file_id": "<file id>"|null}`. Missing keys = Aavya defaults. An empty or
  null theme = the Aavya theme.
- **Logo:** a file from the workspace's Files, PNG or JPEG only (no SVG: it can carry script), ≤ 1 MB. Checked on save
  (exists, same workspace, type, size). Served by `GET /apps/{id}/logo?version=live|draft` to anyone who can open that
  version of the app (draft: people who can edit it), with `Content-Type` from the file and
  `Content-Security-Policy: default-src 'none'`. If the file is later deleted, the app shows its name instead.
- **Colours:** the web app derives, for light and dark: `--md-primary`, `--md-on-primary` (black or white, whichever
  has the higher contrast), `--md-primary-container`, `--md-on-primary-container` (mix with white/black), and the
  focus ring, and sets them on the app root (`.app-theme`) with `style`. Corners map to `--md-shape-*` scales;
  density to a spacing scale class. Mode: `light`/`dark` force the app area; `system` follows the device (the
  Hephaestus toggle is hidden in a themed app that forces a mode).
- **Editor:** a Theme panel (top-bar button) with a colour picker plus hex field, preset swatches (Aavya indigo plus
  five), mode/corner/density segmented buttons, logo picker (Files), "Reset to Aavya". A contrast note when the
  primary colour against the surface is below 3:1 ("Buttons may be hard to see"). Changes apply to the canvas at once
  and autosave with the draft.
- **Runtime:** `/a/[slug]/[page]` applies the published theme and shows the logo (else the app name) in its header.

### Chart block

- Block type `chart` (schema-driven settings): `title`, `kind` (`bar` | `line`), `source` (`query` | `objects`), then
  - query: `query` (saved query), `x` (column), `y` (column, numeric);
  - objects: `object_type`, `group_by` (property, not masked), `bucket` (`day` | `week` | `month`, only for date and
    datetime properties), `filter_property` + `filter_value` (one equality filter; masked rule applies), `last` (optional, 1–100),
    `limit` (≤ 100).
- **Data** through the existing block-data route, returning `{"points": [{"x", "y"}], "truncated", "x_kind":
  "time"|"category", "y_label"}`:
  - query: runs the saved query as the viewer (same permission, masking and audit as tables); non-numeric Y values
    are skipped and counted in a note; first 200 rows.
  - objects: new `objects` request `{"action": "count", "type", "group_by", "bucket"?, "filters"?, "limit"?}` →
    `SELECT <bucketed column>, COUNT(*) FROM … WHERE <row filter> AND <filters> GROUP BY 1 ORDER BY 1 DESC LIMIT n`
    (returned oldest first; see decision 3).
    Bucketing per database (Postgres `date_trunc`, MySQL `DATE_FORMAT`, DuckDB `date_trunc`, SQLite `strftime`).
    Refuses a masked `group_by` (422). Allowed types = the block's own type (as for other object blocks). The agent
    tool gets `count` too (it is the same compiler), described in the block text.
  - Publishing checks the chart's references like other blocks (query exists; type, property and bucket valid in the
    published ontology).
- **Rendering:** SVG with axes, gridlines, value labels on hover/focus, a visually hidden data table for screen
  readers, the theme's primary colour for the series; empty state "No data yet"; error state as other blocks.

### Compare (draft versus live)

- In the Versions panel: **Compare** opens a full-width view with a page picker and two columns titled "Draft" and
  "Live (version N)", each rendering that page with its own definition and theme through `BlockRenderer` (live data
  for both, as the builder preview does today). Blocks that exist only on one side are marked "New" / "Removed".
- Below 900 px: one column with a Draft | Live toggle. Not available until the app has been published once.

### Security summary

- Theme: validated keys only; colours as hex; no stored CSS; logo PNG/JPEG only, served with `default-src 'none'`.
- Charts: same permissions and masking as tables / object tables; `count` refuses masked grouping; every chart read is
  audited like a table read (no values).
- New route `/apps/{id}/logo` covered by the route-security sweep.

## Left to the builder

- Exact colour-mixing ratios and the five preset swatches; corner and density scales.
- Axis tick choice, number formatting, date label formats.
- Whether Compare lives in the Versions panel or as its own route (`/apps/[id]/compare`).
