# Knowledge slice 2 (design)

_15 Nov 2026. Vaibhav said "yes" to starting Knowledge slice 2 and has handed scope calls to Claude; these are Claude's._

## Why
Knowledge slice 1 answers from approved pages by **matching words** only, so a question phrased differently from the
page ("how do I book a scan" vs a page titled "Imaging appointments") misses it, while document passages are already
found by meaning. Owners also have no screen to rename a knowledge base, change its sensitive flag or delete it (the
API exists). And a few small slice-1 review items are still open.

## Goals
1. **Pages found by meaning too.** When a page version is approved, its title + type + text are embedded (the same
   local model as documents; nothing leaves the deployment) and stored with that approved version. Search ranks
   approved pages by meaning plus word matches; a page is a candidate when words match OR meaning reaches a minimum
   score. Pages approved before this slice get their vector the first time a search needs it (then stored).
2. **Knowledge base settings** (web, on the knowledge base page): name, description, sensitive flag (lowering it is
   reviewer-only, as the API already enforces), and Delete by typing the knowledge base's name.
3. **Deferred slice-1 items:** a non-numeric search `limit` answers 422 (not 500); agent cards look up knowledge-base
   names only in the agent's workspace; re-importing an unchanged OKF bundle creates no new draft versions; the Export
   link shows the refusal instead of saving it as a file.

## Non-goals (slice 3)
OCR for scanned pages (needs a vision model under a data agreement for patient documents), pgvector (needs the
Postgres image switch), keyboard support for tabs, unsaved-edit warnings.

## Anti-goals
A draft or unapproved page reaching agents through the new vectors; vectors of an older approved version answering
after a newer one is approved; a viewer seeing settings they can't use.

## Approaches
- **Vector stored on the approved page version (chosen):** one nullable JSON column on `knowledge_page_versions`,
  computed at approval; old pages filled lazily. Small, exact, matches how passages store vectors.
- Embed every page at search time: no migration, but re-embeds every page on every question. Rejected.
- Split pages into chunks like documents: better for very long pages, more moving parts; pages are short by design.
  Rejected for now.

## Decisions
Score = meaning (cosine) + 0.15 × word hits (title hits count double), candidates: word hits > 0 or meaning ≥ 0.30;
top 3 pages as today. Settings live in a "Settings" tab on the knowledge base page. Delete needs the exact name.
