# HelixDB graph and meaning search — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A HelixDB copy of the published ontology (keys, links, vectors) so agents can search records by meaning and follow up to 3 links, and owners can explore a record's connections — with HelixDB optional.

**Architecture:** One module (`services/helix.py`) owns every HelixDB call behind a small `GraphStore` interface, with an in-memory implementation for tests and local demos. A sync service reads each mapped type from its source through the existing read path and writes nodes, edges and vectors. The objects compiler gains `search` and `connections`: HelixDB returns **keys only**; the records themselves are then read from the source with the existing `find` (masking, filters, audit unchanged).

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, httpx, fastembed (existing), Next.js 15 + React Flow (existing), HelixDB standalone server (`ghcr.io/helixdb/helixdb`, pinned by digest).

**Spec:** `docs/superpowers/specs/2026-11-15-helixdb-graph-search-design.md`

## Global Constraints

- HelixDB is optional: `HELIX_URL` empty = off; every existing feature works unchanged when off, down or behind.
- When unavailable, search/connections/Explore answer 503 with: "Graph search is not available right now; use find or related."
- Settings: `HELIX_URL` (empty = off; `memory://` = in-process store, refused when `APP_ENV=production`), `HELIX_API_KEY` (optional), `HELIX_SYNC_MINUTES` default 15 (0 = only on publish and after actions), `HELIX_MAX_RECORDS_PER_TYPE` default 200000.
- Every node and edge carries the workspace id; only `services/helix.py` builds HelixDB requests, and every request filters by workspace.
- Masked values are never embedded, never keyword-searched, matched only by whole-value `=`, never returned unmasked. "Masked" = `objects.property_masks(entry, mapping, record)` has the property.
- Searchable text of a record = its `text`-type properties with no mask, as `"<label or name>: <value>"` lines.
- Vectors come from `embeddings.embed` (local model); nothing leaves the deployment.
- `connections`: at most 3 steps; `limit` default 50, max 200. Explore: at most 200 nodes on screen.
- Explore needs `build.data.view`; "Sync now" needs `build.ontology.edit`.
- Never stage `apps/api/uv.lock` or `apps/worker/uv.lock`; keep CRLF in `builtin_nodes.py`, `workflow.py`, `sensitive.py`.

**Plan decision (narrower than the spec, same intent):** nodes store only `ws`, `type`, `key`, `src`, `text_hash` and the vector — **no property values**. Records are always read back from their source through `find`, so masking, freshness and filters stay in one place and HelixDB holds no PHI except vectors of unmasked text. Keyword matching uses `find`'s `contains` on the same searchable properties instead of HelixDB BM25. Explore reads properties the same way.

## Review Focus

1. A record deleted at the source but still in HelixDB until the next sync → search/connections skip keys `find` no longer returns; no error. (Task 4 `test_search_skips_keys_gone_from_the_source`)
2. A mask added on Company data after the last sync → search on that type answers 409 "being updated" until re-synced. (Task 3 `test_mask_change_blocks_search_until_resynced`)
3. Two workspaces with the same type names and keys → never see each other's nodes. (Task 2 `test_workspaces_never_mix`, Task 4 `test_connections_stay_in_the_workspace`)
4. A link whose `via` points at a key in another database → the edge is still built (cross-database). (Task 3 `test_links_across_databases`)
5. HelixDB unreachable during a sync → previous copy kept, status "unavailable", nothing raised into the request that triggered it (publish still 200). (Task 3 `test_publish_succeeds_when_helix_is_down`)

---

### Task 1: Masked properties accept only whole-value `=` (find, related, and later search/connections)

**Files:**
- Modify: `apps/api/app/services/objects.py` (`_where`, `_order`, `_find`)
- Test: `apps/api/tests/test_objects.py`

**Interfaces:**
- Produces: `objects.check_masked_use(filters: list[dict], order: Any, masks: dict[str, str], type_name: str) -> None` — raises `ServiceError(422)` for any filter on a masked property whose op is not `=`, any `any`-group member on a masked property (search box), and any order by a masked property. Called by `_find` before compiling.

- [ ] **Step 1: Failing tests** in `test_objects.py` (use the existing clinic fixtures; `patient.first_name` masked `initials`):
  - `test_masked_property_whole_value_match_is_allowed`: find patient with `{"property": "first_name", "op": "=", "value": "<full stored name>"}` → 1 row, value masked.
  - `test_masked_property_partial_match_is_refused`: ops `contains`, `!=`, `<`, `in`, `is_null`... → 422 with "masked" in the message. (Decision: only `=`; `in` refused too, since a long list enumerates values.)
  - `test_masked_property_order_is_refused`: order `first_name` → 422.
- [ ] **Step 2:** Run `pytest tests/test_objects.py -k masked` → FAIL (partial matches currently succeed).
- [ ] **Step 3:** Implement `check_masked_use` and call it in `_find` (with `property_masks`). Message: `"'{prop}' is masked: only a whole-value match (=) is allowed."`
- [ ] **Step 4:** `pytest tests/test_objects.py tests/test_app_objects.py tests/test_ontology.py` → PASS (the app table search already skips masked columns).
- [ ] **Step 5:** Commit `fix(objects): masked properties accept only a whole-value match`.

### Task 2: `services/helix.py` — the GraphStore (memory + HTTP), settings, compose

**Files:**
- Create: `apps/api/app/services/helix.py`
- Modify: `apps/api/app/config.py` (4 settings above), `apps/api/app/production.py` or wherever `check_production_settings` lives (refuse `memory://`), `infra/docker-compose.yml`, `infra/docker-compose.prod.yml`, `infra/production.env.example`
- Test: `apps/api/tests/test_helix.py`

**Interfaces:**
- Produces:
  ```python
  class GraphUnavailable(ServiceError)  # status 503, the Global Constraints message
  @dataclass class GraphNode: key: str; src: int; text_hash: str | None; vector: list[float] | None
  class GraphStore(Protocol):
      def healthy(self) -> bool
      def node_hashes(self, ws: int, type_name: str) -> dict[str, str | None]          # key -> text_hash
      def upsert_nodes(self, ws: int, type_name: str, nodes: list[GraphNode]) -> None
      def delete_nodes(self, ws: int, type_name: str, keys: set[str] | None = None) -> int  # None = whole type
      def replace_edges(self, ws: int, link: str, from_type: str, to_type: str, pairs: list[tuple[str, str]]) -> None
      def delete_link(self, ws: int, link: str) -> None
      def similar(self, ws: int, type_name: str, vector: list[float], limit: int) -> list[tuple[str, float]]
      def neighbours(self, ws: int, link: str, keys: list[str], direction: Literal["out", "in"]) -> dict[str, list[str]]
      def delete_workspace(self, ws: int) -> None
      def delete_source(self, ws: int, src: int) -> None
  def get_store() -> GraphStore | None          # None when HELIX_URL is empty; cached per URL
  def require_store() -> GraphStore              # raises GraphUnavailable when off or not healthy
  ```
  Edge direction: `out` = from the record holding `via` to the record it points at (link `from` → `to`).
- `MemoryGraph` (for `memory://` and tests) and `HttpHelix` (posts operation-tree JSON to `{HELIX_URL}/v2/query` with httpx, header `Authorization: Bearer <key>` when set, 10 s timeout, one retry on 409 for writes). The node layout is documented in the module docstring: label = type name; properties `ws`, `type`, `key`, `src`, `text_hash`; vector on the node; edges labelled by link name with `ws`.

- [ ] **Step 1: Failing tests** (`test_helix.py`, against `MemoryGraph`, and the same test functions parametrised over `HttpHelix` when `TEST_HELIX_URL` is set, skipped otherwise):
  - `test_upsert_and_hashes`, `test_delete_nodes_keeps_the_rest`, `test_similar_ranks_by_cosine`,
  - `test_neighbours_both_directions`,
  - `test_workspaces_never_mix`: ws 1 and ws 2 both have `patient` key `P-1`; `similar`/`neighbours`/`node_hashes` for ws 1 never return ws 2's data; `delete_workspace(1)` leaves ws 2 intact.
  - `test_off_means_none_and_require_raises`: `HELIX_URL=""` → `get_store() is None`; `require_store()` → 503 with the exact message.
  - `test_memory_url_refused_in_production`.
- [ ] **Step 2:** Run `pytest tests/test_helix.py` → FAIL (module missing).
- [ ] **Step 3:** Implement. `HttpHelix`: read the pinned server's docs/OpenAPI for the operation-tree shapes (upsert by (`ws`,`type`,`key`), vector search scoped to `ws`+label, traversal by edge label); keep every JSON shape in this module. Pin the image by digest in both compose files (`helixdb` service, volume at `HELIX_DATA_DIR=/var/lib/helix`, health check on `/healthz`, no published port in prod; API gets `HELIX_URL=http://helixdb:6969`). **Licence:** read the LICENSE/terms of the pinned image; write the finding in the ledger as a Ruling (bundle vs pull from GHCR).
- [ ] **Step 4:** `pytest tests/test_helix.py` → PASS (HTTP variant skipped without `TEST_HELIX_URL`); if Docker is available on the Mac, run once with a real container and note the result in the ledger.
- [ ] **Step 5:** Commit `feat(helix): graph store behind one module (memory and HTTP), settings and compose service`.

### Task 3: Sync — copy the published ontology into HelixDB

**Files:**
- Create: `apps/api/app/services/graph_sync.py`, migration `apps/api/app/migrations/versions/20261115_a6c2e8f0b3d4_graph_syncs.py`
- Modify: `apps/api/app/models.py` (`GraphSyncRecord`), `services/ontology.py` (`publish`, `rollback` → schedule), `services/data_sources.py` (`update_source` dictionary save and delete → schedule / `delete_source`), `services/actions.py` and `services/data_writes.py` callers (applied action → `sync_record`), `services/retention.py` (`purge_workspace` → `delete_workspace`), `app/main.py` (loop)
- Test: `apps/api/tests/test_graph_sync.py`

**Interfaces:**
- Consumes: Task 2 `GraphStore`, `get_store`; `objects._published`, `objects._source`, `objects.property_masks`, `objects.compile_find` (for keyset pages), `data_sources.run_query(..., unmasked=True)`; `embeddings.embed`.
- Produces:
  ```python
  GraphSyncRecord: workspace_id (unique), status ("idle"|"running"|"done"|"failed"|"unavailable"),
                   started_at, finished_at, counts (JSON: type -> records), capped (JSON list of types),
                   failed (JSON: type -> message), mask_prints (JSON: type -> fingerprint), error (text)
  def mask_print(entry: dict, mapping: dict, record: DataSourceRecord) -> str        # sha256 of sorted property_masks
  def searchable_text(entry: dict, masks: dict[str, str], row: dict) -> str
  def sync_workspace(db: Session, workspace_id: int) -> GraphSyncRecord           # full, synchronous; never raises GraphUnavailable (records "unavailable")
  def sync_record(db: Session, workspace_id: int, type_name: str, key: Any) -> None  # one node + its edges; best effort, logs on failure
  def schedule(workspace_id: int) -> None        # run sync_workspace in the background (asyncio task / thread), one at a time per workspace
  def status(db: Session, workspace_id: int) -> dict
  def stale_types(db: Session, workspace_id: int, definition: dict) -> set[str]   # types whose current mask_print != synced one
  ```
- Sync algorithm per type: read rows (key, every `via` column of links leaving this type, searchable properties) in keyset pages of `record.max_rows` ordered by key, mapping row filter applied, up to `HELIX_MAX_RECORDS_PER_TYPE` (then add to `capped`); embed only rows whose `sha256(text)` differs from `node_hashes`; `upsert_nodes`; `delete_nodes(keys not seen)`. After all types: for each link, `replace_edges` from the collected `via` values (only pairs whose target key exists as a node of the target type). Types/links no longer published: `delete_nodes(type)` / `delete_link`. A type that raises keeps its old nodes and goes to `failed`.

- [ ] **Step 1: Failing tests** (`HELIX_URL=memory://` via monkeypatched settings; a DuckDB store with `patients`, `referrals(reason text, patient_id, doctor_id)`, `doctors`, and `tasks(doctor_id)` built with `store_import`, published with links `referral_patient`, `referral_doctor`, `task_doctor`; helper `_graph_store_fixture` reused by Tasks 4–6):
  - `test_publish_syncs_nodes_edges_and_vectors`: after publish (call `sync_workspace` directly in tests; `schedule` is patched to run inline), counts = rows per type; `neighbours(ws, "referral_patient", ["P-1"], "in")` = the patient's referrals; referral nodes have vectors, patient nodes (only masked text) have none.
  - `test_masked_text_is_never_embedded`: monkeypatch `embeddings.embed` to record inputs; the patient name never appears in any input.
  - `test_resync_embeds_only_changed_text`: change one referral's reason, sync → `embed` called with exactly one text; delete a row at the source → its node is gone.
  - `test_links_across_databases`: `doctors` in a second store → `referral_doctor` edges still built.
  - `test_cap_marks_type_capped` (cap 2 via settings).
  - `test_publish_succeeds_when_helix_is_down`: store whose `healthy()` is False → publish 200; status "unavailable".
  - `test_mask_change_blocks_search_until_resynced`: (with Task 4's search; mark `xfail(strict=True)` until Task 4 lands, or place it in Task 4) — here assert `stale_types` returns `{"referral"}` after adding a mask on `referrals.reason` through `update_source`, and `{}` after `sync_workspace`.
  - `test_applied_action_updates_its_node`: an `add_note`-style action changing `reason` → `sync_record` re-embeds that record.
  - `test_deleting_a_store_or_workspace_removes_its_nodes`.
- [ ] **Step 2:** `pytest tests/test_graph_sync.py` → FAIL.
- [ ] **Step 3:** Implement; migration (down drops the table); loop in `main.py` like `_retention_loop` (every `HELIX_SYNC_MINUTES`, all workspaces with a published ontology, only when `get_store()` is not None); hooks call `schedule` after the DB commit, wrapped so a failure never breaks the caller.
- [ ] **Step 4:** `pytest tests/test_graph_sync.py tests/test_ontology.py tests/test_actions.py tests/test_data_stores.py tests/test_retention.py` → PASS.
- [ ] **Step 5:** Commit `feat(graph): sync the published ontology into HelixDB (nodes, links, vectors)`.

### Task 4: `search` and `connections` on the Business objects block / agent tool

**Files:**
- Modify: `apps/api/app/services/objects.py` (`ACTIONS`, `run_request`, `describe`), `apps/core/agentforge_core/builtin_nodes.py` (block description and `validate_objects_config` wording only; CRLF), worker tool description if it lists actions (`apps/worker/workflow.py` `objects_tool_config`; CRLF)
- Test: `apps/api/tests/test_graph_objects.py`, `apps/core/tests/...` only if the validator text is asserted

**Interfaces:**
- Consumes: Task 2 `require_store`, Task 3 `stale_types`, `_find`, `check_masked_use`.
- Produces request/response shapes:
  ```
  {"action": "search", "type": T, "text": str (1..500 chars), "filters": [...], "limit": 1..200 (default 20)}
    -> {"type": T, "rows": [...masked, each with "_score"], "row_count", "truncated", "source", "masked_columns"}
  {"action": "connections", "type": T, "key": K, "path": [{"link": L, "filters": [...]}] (1..3), "limit": 1..200 (default 50)}
    -> {"type": end type, "rows": [...masked], "paths": {"<end key>": [[type, key], ...]}, "row_count", "truncated"}
  describe -> adds "graph": bool (store configured and healthy)
  ```
- `search`: refuse types in `stale_types` (409 "'T' is being updated after a masking change; try again in a few minutes."); vector = `embed([text])`; candidates = `similar(..., limit*5 capped 500)` ∪ keys from `find` with an `any` group of `contains` over the type's searchable (unmasked text) properties; then one `_find` with `key in candidates` + the request's filters (masked rule from Task 1), ranked by vector score (keyword-only hits after, score 0); keys missing at the source are skipped.
- `connections`: start key must exist via `_find` (row filter applies); each step: `neighbours` by link and direction (link `from` == current type → `out`, else `in`), then `_find` on the step's type with `key in` + step filters to keep only allowed, existing, matching records; every type on the path must be in the block's allowed types; paths tracked per end key; stop early when a step is empty.
- Audit: through the existing `reads` collector, like `find`.

- [ ] **Step 1: Failing tests** (fixture from Task 3):
  - `test_search_by_meaning`: "chest pain" ranks the "angina" referral first (use the real local model if installed, else monkeypatch `embed` with a deterministic fake that maps both to near vectors — keep one assertion that doesn't depend on model quality: the exact-word referral is returned).
  - `test_search_filters_and_masked_rule`: filter `status = open` applies; `contains` on a masked property → 422.
  - `test_search_skips_keys_gone_from_the_source`.
  - `test_connections_three_steps`: patient → referrals (status open) → doctors → tasks; `paths` lead back to the patient.
  - `test_connections_refuses_types_outside_the_block` (403) and `> 3` steps (422).
  - `test_connections_stay_in_the_workspace`: same keys in another workspace never appear.
  - `test_graph_off_answers_503` with the exact message; `describe` says `"graph": false`.
  - `test_mask_change_blocks_search_until_resynced` (409, then OK after `sync_workspace`).
  - `test_results_are_masked_and_audited`: patient rows masked; one field-access audit row per request.
- [ ] **Step 2:** `pytest tests/test_graph_objects.py` → FAIL.
- [ ] **Step 3:** Implement; update block/tool descriptions with the two request examples above.
- [ ] **Step 4:** API, core and worker suites → PASS (`$HOME/pgtest.sh` for API).
- [ ] **Step 5:** Commit `feat(objects): search by meaning and follow up to 3 links`.

### Task 5: Graph routes — status, sync now, explore

**Files:**
- Modify: `apps/api/app/routes/ontology.py`, `apps/api/app/services/graph_sync.py` (or a small `services/graph_explore.py`), `apps/api/tests/test_route_security.py` (if routes need listing)
- Test: `apps/api/tests/test_graph_routes.py`

**Interfaces:**
- Produces:
  - `GET /workspaces/{ws}/ontology/graph/status` (`build.data.view`) → `status()` dict plus `"enabled": bool`.
  - `POST /workspaces/{ws}/ontology/graph/sync` (`build.ontology.edit`, 2/min) → 202 `{"status": "running"}`.
  - `POST /workspaces/{ws}/ontology/graph/explore` (`build.data.view`, 60/min) body `{"type", "key"? , "text"?}` → with `text`: `search` results (limit 20); with `key`: `{"record": masked row|None, "links": {link: {"type", "rows" (≤50), "direction"}}}` for every link touching the type (one-step `connections` each). Allowed types = all published types. Audited like `/try`.
- [ ] **Step 1: Failing tests:** viewer without `build.data.view` → 403 on status/explore; editor → 403 on sync; explore by key returns neighbours across both directions; explore when off → 503; outsider → 403/404 (route sweep).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** API suite + route sweep PASS. **Step 5:** Commit `feat(graph): status, sync now and explore routes`.

### Task 6: Explore tab (web), demo data and browser tour

**Files:**
- Modify: `apps/web/app/ontology/page.tsx` (tabs: Model | Explore), `apps/web/lib/api.ts`, `apps/web/app/material.css`
- Create: `apps/web/components/ontology/explore.tsx`, `apps/api/scripts/seed_graph_demo.py` (creates the demo DuckDB store and publishes the ontology for a workspace; idempotent; never touches other data), tour `$HOME/tour/graph.cjs` (not in the repo)

**Interfaces:**
- Consumes: Task 5 routes.
- UI copy: status line `"Last updated {relative time} · {n} records"`; off: `"Graph search is off. Ask your administrator to turn on HelixDB."`; capped: `"{type}: showing the first {n} records."`; owners see `"Sync now"`.
- Explore: type picker + search box (meaning) or key; results list; opening a record draws it and its neighbours with React Flow (node = type label + key + first shown property); clicking a neighbour expands it (merge, max 200 nodes, then `"Too many to show — open a record to focus on it."`); side panel shows the masked record. At widths < 600 px: no canvas; neighbours as a list grouped by link.
- [ ] **Step 1:** `tsc` and `next build` pass.
- [ ] **Step 2:** Tour with `HELIX_URL=memory://` on the tour API: seed demo, open Explore, search "chest pain" (angina referral in results), open patient P-1, expand a referral to its doctor, check side panel masking; Sync now as owner; 390 px has no sideways scroll; no console errors. Screenshots to `.devkit/screens/graph/`.
- [ ] **Step 3:** Commit `feat(web): Explore the ontology as a graph`.

### Task 7: Docs and final review

- [ ] Update `claude/next-steps.md` (project doc): Done row, counts, rules (graph optional; masked `=` only; Explore permission), migration `a6c2e8f0b3d4`, how to turn HelixDB on, licence finding; next item App builder slice 3.
- [ ] Final whole-slice review (fresh reviewer, read-only), fix Critical/Important with RED→GREEN tests, ledger minors; move the ledger to `.devkit/sdd/`.
