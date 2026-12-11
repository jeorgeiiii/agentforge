# HelixDB slice 2a - graph blocks for apps (design)

_15 Nov 2026. Vaibhav handed the choice to Claude ("aap decide karo and start"); the calls below are Claude's._

## Why
HelixDB slice 1 gave agents meaning search and multi-step connections over a masked copy of the published ontology,
and gave builders Ontology › Explore. People using **apps** get nothing from it yet. The App builder already shows
one-step links on a record page (SQL `related`); what only the graph can add is (a) **search by meaning** across a
type, and (b) **connections two or three links away**, also across databases. Example (medical office): from a
patient message, "this patient's open referrals" (message → patient → referral); from a patient, every lab
follow-up and task-worthy record without the builder writing SQL.

## Goals
- **Search block** (`object_search`): one object type; a search box; results ranked by meaning plus words (the
  existing objects `search` request), showing chosen properties; a row opens a record page (`open_page`).
- **Related block** (`object_related`): on a record page (`?key=`), follow a fixed path of 1-3 links from the page's
  record (the existing objects `connections` request); show the records at the end with chosen properties and the
  path that led to each; rows open a record page.
- Builder: settings for both from the schema form, with a new **ordered path picker** (each step lists the links of
  the type reached so far) and a properties picker for the type at the end of the path.
- Same guarantees as other object blocks: data read as the viewer with `build.data.view`, masked per property, only
  the block's own types (and the types along its path) can be read, published ontology only.
- Clear states: graph search off (no `HELIX_URL`), being updated after a masking change (409), no record key, nothing
  found, the graph unreachable - never a raw error.
- Medical demo: the Command Center gets a "Search patients" block and a related panel on the Messages→patient flow.

## Non-goals (later slices)
A customer's own HelixDB (Dorados) and builder-saved HelixQL queries; several types in one search; several paths in
one Related block (use several blocks); agent memory and a knowledge entity graph; writing through the graph.

## Anti-goals
A block that shows more than the viewer could see in an Object table; a masked value searched, matched or shown;
a search that works only when HelixDB is up but fails noisily for every viewer when it isn't.

## Approaches considered
1. **New blocks over the existing objects requests (chosen).** `search` and `connections` already enforce masking,
   allowed types, stale masks and read-back from the source database; the blocks are thin. Cost: one type per Search
   block and one path per Related block.
2. Extend `object_detail` with "graph links" next to its SQL links. Smaller UI, but mixes two engines in one block and
   a record page would fail as a whole when HelixDB is down. Rejected.
3. A free "Explore" block (the Ontology › Explore screen inside apps). Most powerful, but it lets viewers wander every
   type; apps must stay scoped to what the builder chose. Rejected.

## Decisions (Claude's)
- Search limit default 20 (max 50); Related limit default 25 (max 50). The search box needs at least 2 characters.
- Related shows each row's path as small "via" chips (keys masked as their type's key is shown).
- Publish check: the path's links connect step by step from `object_type`; `properties` belong to the type at the
  end of the path (Related) or to `object_type` (Search); `open_page` is a page path of this app.
- Errors from the graph map to block states: 503 → "Graph search is off/unavailable", 409 → "being updated".
- Rate limits: the existing app block data route limit applies.

## Left to the builder (implementer)
Exact web layout and copy within the app's existing block styles; test fixtures (the in-memory graph from slice 1).
