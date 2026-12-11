# HelixDB: graph and meaning search over the ontology (design)

_Status: ready for approval · 15 Nov 2026 · owner: Vaibhav · slice 4 of the data stores / knowledge / ontology design
(`2026-11-15-data-stores-knowledge-ontology-design.md`), first part_

## Why

The ontology (slices 3a, 3b) names the business: patients, referrals, doctors, appointments and the links between them.
Agents and apps can read one object type at a time and follow **one** link, inside **one** database. Two kinds of
question still can't be answered:

1. **Questions that walk several links.** "Which open referrals of this patient go to a doctor who has pending tasks?"
   needs patient → referral → doctor → task. Today an agent makes one call per hop and stitches the answer itself, and
   cannot follow a link that crosses from the clinic's database into a Hephaestus store.
2. **Questions by meaning.** "Referrals about chest pain" should find "angina" and "chest discomfort". Search today is
   exact text (`contains`).

HelixDB is a graph-and-vector database (Apache-2.0 repository) built for both. Vaibhav's direction: offer HelixDB in
Hephaestus, covering the Dorados pattern; agents and the owner should both get value from it.

**Success for this slice** (on a seeded demo store with patients, referrals with a free-text reason, doctors and
tasks, linked to each other; the clinic database is checked separately for sync only, since its referrals have no
reason text and no doctor link): an agent answers "which of this patient's referrals are stuck, and with whom?" with
`find` (to get the patient) plus one `connections` call; the front desk, through an agent chat in an app, finds
referrals by meaning ("chest pain"); the owner opens a patient in an Explore view and clicks through to everything
connected. With HelixDB switched off,
everything that worked before still works.

## Goals

- A **HelixDB server next to the deployment** (one container, pinned version, persistent volume), switched on by
  configuration. Off by default.
- A **copy of the published ontology's objects in HelixDB**: one node per record of every mapped type, one edge per
  link, and a vector per record built from its searchable text. Kept fresh by Hephaestus (sync).
- Two new requests on the **Business objects block / agent tool**:
  - `search` — records of a type by meaning (vector plus keyword), with optional exact filters;
  - `connections` — from one record, follow up to 3 named links, with filters at each step.
- An **Explore** tab on Build › Ontology: pick a type and record, see it and its neighbours as a graph, expand by
  clicking.
- **The same rules as today**: workspace isolation, permission keys, masking per property, audit of reads.

## Non-goals (this slice)

- Connecting a customer's own HelixDB and builder-written saved queries (next slice; the Dorados case).
- Agent long-term memory, entity graph from knowledge documents, app blocks (Related panel, Search block), writing
  through HelixDB. Later slices.
- HelixDB as the place where business data lives. The source stays the database the type is mapped to.
- Helix Cloud. Self-hosted server only.

## Anti-goals (would be a failure even if it works)

- **HelixDB becomes required.** If it is off, down or behind, every existing feature works unchanged; only search,
  connections and Explore say "graph search is not available right now".
- **A way around masking.** A masked property must not be readable, searchable, or guessable through HelixDB
  (the same lesson as the 3b search fix).
- **One workspace sees another's records.**
- **PHI leaves the deployment.** Vectors come from the local model already used by Knowledge; HelixDB runs inside the
  deployment.
- **Queries scattered through the code.** HelixDB's query language has changed twice; one module talks to it.

## Constraints

- HelixDB today: queries are JSON operation trees sent to `POST /v2/query` (Cypher at `/v2/cypher` too); nothing is
  deployed on the server. Self-hosting uses the standalone image `ghcr.io/helixdb/helixdb` (v0.0.12 in the docs on
  15 Nov) with `HELIX_DATA_DIR` on a mounted volume; single node. Writes conflicting with each other fail with 409 and
  must be retried by the caller.
- **Licence check before shipping:** the repository is Apache-2.0; confirm the licence of the exact server image we
  pin (one third-party listing says the server source is not in the open repository). If the image is not freely
  redistributable, the deployment pulls it from GHCR rather than us bundling it. Record the result in the plan.
- Vectors: the Knowledge embedding model (fastembed, BAAI/bge-small-en-v1.5, 384 dimensions), in the API process.
- Record counts: the medical office has thousands, not millions. Cap per type: 200,000 records (configurable); a type
  above the cap is synced up to the cap and the Explore page says so.
- Tests must run without a HelixDB server (a fake that implements the same small interface), plus one optional test
  against a real container when `TEST_HELIX_URL` is set (as with `TEST_PG_ADMIN_URL`).

## Calls made after the builder check (Claude's, for Vaibhav to check)

1. **Front desk access** is through agents (an agent chat block in an app already exists). Explore is a builder tool
   (`build.data.view`). A front-desk Search block is a later slice.
2. **A mask change outside a publish** (a database's masking edited on Company data, or a dictionary save) starts a
   sync of the types mapped to that database; until it finishes, `search` on those types is refused ("being
   updated") and their vectors are not used. Each node stores the mask fingerprint it was built with; a mismatch
   blocks search on that type.
3. **Dorados:** Dorados is TypeScript and Hephaestus is Python, so no code is shared. `services/helix.py` is
   Hephaestus's own; the node layout (label = type, `ws`/`type`/`key`/`src` properties, edges named by link) is written
   down in the module so a Dorados pack can map to it later. The parent design's "named queries only" rule was about a
   customer's own HelixDB and about free text from a model: here every query is built by Hephaestus's compiler from a
   structured request (as SQL is for `find`), which keeps its intent. Saved queries arrive with the customer-HelixDB
   slice.
4. **Masked properties in filters (Vaibhav, 15 Nov):** only a whole-value exact match (`=`) on a masked property;
   `contains`, ranges and ordering on masked properties are refused (422). Results stay masked. The same rule is applied
   to `find` and `related` in this slice (closing the 3a deferred minor), so "Mrs. Sharma" works by her full stored
   name and nothing can be spelled out letter by letter.

## Approaches considered

**How data gets into HelixDB**
- **A. Copy on publish, refresh on a timer, record-level refresh after actions (chosen).** Works for every database,
  including the clinic's, which Hephaestus can only read. Cost: up to one refresh interval (15 minutes default) of
  staleness for changes made outside Hephaestus.
- B. Outbox / change capture (Dorados ADR-002). Near real-time, but only for databases Hephaestus writes itself; the
  clinic database has no outbox. Rejected for now; can be added for stores later.
- C. No copy; answer at question time from the source databases. No vectors and no cross-database graph, so it
  doesn't deliver either goal. Rejected.

**Isolation between workspaces**
- **One HelixDB, every node and edge carries its workspace; every query is built by Hephaestus and starts from that
  workspace (chosen).** Tests prove a query from workspace A never returns workspace B's nodes.
- One HelixDB per workspace: strongest isolation, but one container per workspace. Rejected for now.

**How we talk to HelixDB**
- **Our own small client over the documented HTTP contract, in one module (chosen, builder may switch to the pinned
  official Python SDK if it is clearly simpler).** Either way only `services/helix.py` knows the query format.

## The design

### Configuration and server

- Settings: `HELIX_URL` (empty = off), `HELIX_API_KEY` (optional), `HELIX_SYNC_MINUTES` (default 15, 0 = only on
  publish and after actions), `HELIX_MAX_RECORDS_PER_TYPE` (default 200,000).
- `infra/docker-compose.yml` and `docker-compose.prod.yml` get a `helixdb` service with the pinned image (digest),
  a named volume at `HELIX_DATA_DIR`, no published port in production (internal network only), and a health check.
- `GET /health` style check is used before every sync; if the server is unreachable the sync records "unavailable"
  and retries next interval.

### The copy (what lives in HelixDB)

- **Node** per record: label = object type name; properties: `ws` (workspace id), `type`, `key` (the record's key as
  text), `src` (data source id), the record's **property values** for every mapped property, and `synced_at`.
  Values are stored unmasked (inside the deployment, like the source); masking happens when Hephaestus reads them back.
- **Edge** per link instance: label = link name, from the record holding `via` to the record it points at, with `ws`.
  Edges are built after nodes, matching `via` values to keys — this is what makes links across databases work.
- **Vector** per record: from the record's **searchable text** = the values of its text properties that have **no
  mask** (property mask and database mask both empty), joined with property labels. A record with no searchable text
  gets no vector. Masked values are never embedded and never in the keyword index.
- Node identity: (`ws`, `type`, `key`). Upserts are idempotent.

### Sync

- Runs in the API process as a background loop (the retention loop's pattern), one workspace at a time, one sync per
  workspace at a time (lock row).
- **Full sync** of a workspace: for every type in the published ontology with a mapping, read its records through the
  existing objects layer **unmasked, internally** (`raw=True`, mapping's row filter applied), up to the cap, in pages;
  upsert nodes; embed changed searchable text only (hash of the text kept on the node); rebuild that type's edges;
  delete nodes of that type not seen in this sync. Types removed from the ontology have their nodes deleted.
- **Triggers:** ontology publish or roll back (full sync of that workspace, started right after the publish response);
  the timer (full sync of every workspace with a published ontology, when `HELIX_SYNC_MINUTES` > 0); an applied action
  (re-read that one record, upsert its node and edges; created records too).
- A deleted data source removes its nodes; a deleted workspace removes all its nodes (retention job).
- State per workspace in a new table `graph_syncs` (workspace, status, started/finished, counts per type, error,
  capped types). Shown on the Explore tab ("Last updated 4 minutes ago · 1,240 records").
- Errors: one type failing (source unreachable) keeps that type's previous copy and is reported; others continue.

### Business objects block / agent tool: two new requests

```
{"action": "search", "type": "referral", "text": "chest pain", "filters": [...], "limit": 20}
{"action": "connections", "type": "patient", "key": "P-104",
 "path": [{"link": "referral_patient", "filters": [{"property": "status", "op": "=", "value": "open"}]},
          {"link": "referral_doctor"}], "limit": 50}
```

- Allowed only for the types the block was built with (every type on the path must be allowed), as today.
- `search`: vector similarity on the type's vectors, combined with keyword match on the same searchable text; exact
  `filters` use the existing filter shape; on a masked property only `=` is allowed (decision 4 above). Returns records ranked, with a `score`.
- `connections`: up to 3 steps; each step names a link of the current type and may filter the next type's records
  (masked properties: `=` only, as above). Returns the records at the end of the path plus, for each, the path that led
  there (keys and types), capped by `limit` (default 50, max 200).
- Results are masked per property exactly like `find` (the same `property_masks`), audited like `find` (types,
  properties returned, count; never values), and pass the sensitive-type AI-key check unchanged.
- `describe` gains `"graph": true|false` so the agent knows whether search and connections are available.
- When HelixDB is off or unavailable: 503-style error "Graph search is not available right now; use find or related."

### Explore tab (Build › Ontology)

- Who: anyone with `build.data.view` (viewers can read the ontology already; Explore shows data, so it needs data
  view). Owners see a "Sync now" button (`build.ontology.edit`).
- Pick a type, search by meaning or key, open a record: it appears as a node with its neighbours (one hop), drawn with
  React Flow (already used by the canvas). Click a neighbour to expand it; a side panel shows the record's properties
  (masked). Cap of 200 nodes on screen with a "too many to show" note.
- Status line from `graph_syncs`; warnings for capped types and failed types.
- Mobile: the graph becomes a list of neighbours grouped by link (no canvas at 390 px).

### API

- `POST /workspaces/{ws}/ontology/graph/sync` (owner), `GET /workspaces/{ws}/ontology/graph/status`,
  `POST /workspaces/{ws}/ontology/graph/explore` (body: type, key or text, expand) — all through the same compiler as
  the agent requests, so Explore can't see more than an agent with all types would.
- Internal objects route accepts the two new actions.
- Route-security sweep covers the new routes.

## Security summary

- Workspace: every node/edge has `ws`; the only code that builds HelixDB queries adds it; tests with two workspaces.
- Masking: masked values stored but never embedded or keyword-indexed, matched only by whole-value `=`, never
  returned unmasked; a mask change blocks search on the affected types until they are re-synced.
- Permissions: block and agent use as today; Explore needs `build.data.view`; sync is owner-only.
- Audit: same field-access audit as `find`.
- Data location: HelixDB runs inside the deployment; no published port in production; vectors are local.

## Left to the builder

- Exact HelixDB operation-tree JSON for upsert, vector search, keyword search and multi-hop traversal, checked against
  the pinned server version; whether the keyword half uses HelixDB's BM25 or is dropped if it complicates ranking.
- Page size for reading sources; batching of upserts; retry on 409.
- Whether to use the official Python SDK or a hand-written client.
- The Explore layout details (within the Material 3 style already used).

## Rollout

- Migration for `graph_syncs`. HelixDB off by default; turning it on = start the container and set `HELIX_URL`.
- The plan's last task: a browser tour on a store with patients, referrals and doctors (search "chest pain", a
  3-step connection, Explore with expand), and the usual final review.
