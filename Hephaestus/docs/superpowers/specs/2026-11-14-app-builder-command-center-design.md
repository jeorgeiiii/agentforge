# App builder v1: the Command Center set (PRD A-01, A-02, A-06, A-07)

_Status: draft for review · 14 Nov 2026 · owner: Vaibhav_

## Goal

Let a builder put together the screens people work in, with agents inside, without writing a frontend.
Success for v1: the medical pilot's **front-desk Command Center** is built in the App builder, not in code:
a page with today's appointments (table), open tasks (Inbox list), a "New patient intake" form that runs the intake
agent, and a chat with the front-desk agent.

Out of scope for v1 (later releases): data entities and lifecycles (A-03, A-04), app templates gallery (A-09),
public or embedded apps (sharing outside the organisation), custom code blocks, charts beyond one simple bar/line.

## What a builder does

1. **Apps > New app**: name it. It opens the builder with one empty page.
2. **Add pages** (left rail): title and a short path such as `front-desk`.
3. **Add blocks** to a page from a palette. A page is a list of **rows**; each row holds blocks on a 12-column grid
   (widths 3, 4, 6, 8 or 12). Drag to reorder blocks in a row and rows on the page.
4. **Set up a block** in the right-hand inspector. Each block type declares its settings as a JSON schema, and the
   inspector draws the form from that schema (A-02 "config-driven components"), so adding a block type needs no new
   inspector code.
5. **Theme** (A-06): primary colour, light/dark/system, corner roundness, density, and a logo from Files.
   The preview updates as you change it. The Aavya theme is the default.
6. **Save** keeps a draft (autosave). **Publish** freezes a numbered version; people see only published versions.
   **Versions** lists them, shows who published when, and can roll back (A-07). Draft and live can be previewed side by side.

## Blocks in v1

| Block | Shows | Data from | Notes |
|---|---|---|---|
| Heading and text | Title, short Markdown | The block itself | No HTML |
| Metric | One number with a label and trend | A saved query, or a built-in count (open tasks, runs today, failed runs) | |
| Table | Rows with chosen columns, search, paging | A saved query, or the Inbox | Row click can open a detail panel or run an agent with the row |
| Task list | Open tasks assigned to a person or role | The Inbox (R-08) | Mark done, reassign, as the viewer's permissions allow |
| Agent form | Fields for the agent's inputs, then the result | A published agent | Fields come from the agent card's inputs (R-05); approvals show inline |
| Agent chat | A chat panel | A published agent with a chat trigger | Same chat as the published chat link |
| Chart | Bar or line over time | A saved query | One series in v1 |

**Saved queries** belong to the app version: a read-only `SELECT` on a company database, with named parameters
(for example `{{ today }}`, `{{ me.email }}`, a page filter). The builder writes and tests them in the inspector.
They run on the server, never in the browser.

## Security (the important part)

- **Apps follow the same ownership and visibility rules as agents** (V-01 to V-08): one owner; private plus named
  people at View or Edit, or the whole workspace; only the owner or a super admin can share, publish, delete or hand over.
- **Viewing an app never grants more than the viewer already has.** Every block calls the API as the viewer:
  - an agent form or chat needs the viewer to be able to run that agent (or the agent to be published for app use);
  - a saved query runs only if the viewer holds `build.data.view` for that database, and the database's masking rules
    apply to the viewer's role, exactly as on Company data;
  - tasks show what the viewer could see in the Inbox.
- **Saved queries are read-only**: parsed and rejected unless a single `SELECT`; row limit and timeout enforced;
  each run is audited with the app, page, block and query, never the result rows.
- New permission keys (module `apps`): `apps.apps.view` (viewers and editors), `apps.apps.build` (editors),
  `apps.apps.publish` (editors, for apps they own). Owners hold all.
- No PHI in app definitions: queries and text are configuration only. Patient data stays in the customer's database.

## How it is built

**API** (`apps/api`)
- Tables: `apps` (workspace, name, slug, owner, visibility, draft definition, draft theme, published version,
  deleted_at), `app_versions` (app, version, definition, theme, created_by, created_at), `app_shares` (as for agents).
- Definition JSON: `{ pages: [{ id, title, path, rows: [{ id, blocks: [{ id, type, width, config }] }] }], queries: [...] }`.
  Validated on save against each block type's schema; unknown block types are refused.
- Endpoints: list and create apps; get, save draft, publish, roll back, versions, share, transfer, delete;
  `GET /apps/{id}/live` (published definition and theme for viewers); `POST /apps/{id}/queries/{query_id}/run`
  (viewer-scoped, read-only); built-in counts reuse existing services.
- Block type registry in one module (`services/app_blocks.py`): type, label, settings schema, data needs. The web
  app reads it from `GET /app-block-types` to draw the palette and inspector.
- Generalise the agent ownership helpers (`graph_access`) into one item-access function used by agents and apps.

**Web** (`apps/web`)
- `/apps`: the list (owner, status, last published), and New app.
- `/apps/[id]/edit`: the builder: pages rail, canvas, inspector, top bar with Theme, Preview, Versions, Share, Publish.
  Drag and drop with `@dnd-kit` (keyboard accessible).
- `/a/[slug]/[page]`: the published app for end users, in the app's theme, inside the normal sign-in but without
  the Hephaestus menu (its own page nav). Each block renders through one `BlockRenderer` shared by builder and runtime,
  so the preview is the real thing.
- Material 3 tokens drive themes, so a theme is a set of token overrides, scoped to the app.

## Error and empty states

- A block whose data fails shows a small error card with the reason and a retry; the rest of the page still works.
- A block the viewer may not use shows "You don't have access to this" instead of data, never an empty table that looks real.
- An agent or query that was deleted or unpublished after the app was published: the block says so; the builder sees
  a warning on publish.

## Testing

- API: validation of definitions, publish/rollback, visibility and sharing, read-only query enforcement
  (`UPDATE`, multiple statements and comments are refused), viewer-scoped access and masking, audit entries.
- Web: type-check, build, and a Playwright tour that builds the front-desk page, publishes it, and opens it as a viewer.
- Cross-browser smoke on the runtime page.

## Delivery in three slices (each one usable)

1. **Apps, pages, blocks, draft and publish**: text, metric, table and task list on saved queries and the Inbox;
   the runtime page; ownership and sharing. (A-01, A-07)
2. **Agents inside apps**: agent form and agent chat blocks, row actions that run an agent. (A-01, R-05 cards)
3. **Themes and the inspector polish**: theme editor with live preview, chart block, versions view with side-by-side
   draft and live. (A-02, A-06)

## Open questions

1. Should end users of an app need a Hephaestus account (current plan: yes, same sign-in; public apps later)?
2. Is a read-only `SELECT` editor acceptable for builders in v1, or should tables only pick a table and columns
   from the data dictionary (safer, less flexible)? Current plan: both, with "pick a table" as the default.
3. Does the Dorados config-driven widget work (after 30 Nov) give us blocks to reuse? If yes, slice 3 adopts them.
