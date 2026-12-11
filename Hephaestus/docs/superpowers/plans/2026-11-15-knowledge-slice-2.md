# Knowledge slice 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pages found by meaning, a knowledge-base settings screen, and the cheap slice-1 review items.
**Architecture:** A vector on each approved page version (migration + approve hook + lazy fill) used by
`knowledge.search`; a Settings tab in `apps/web/app/knowledge/[id]`; small API fixes.
**Tech Stack:** FastAPI/SQLAlchemy/Alembic, Next.js. **Spec:** `docs/superpowers/specs/2026-11-15-knowledge-slice-2-design.md`

## Global Constraints
- Only approved page versions are ever embedded or searched; the vector belongs to the version it was made from.
- Score = cosine + 0.15 × (2 × title hits + body hits); candidates: hits > 0 or cosine ≥ 0.30; top 3 pages.
- Embeddings stay local (`services/embeddings.py`). 390 px, no console errors.

## Review Focus
1. A page approved, then edited (draft) → search still answers from the approved version and its vector. (T1 `test_vector_follows_the_approved_version`)
2. A newer version approved → the older vector is never used. (T1 same test)
3. A page approved before this slice (no vector) → found by meaning; the vector is stored once. (T1 `test_old_pages_get_a_vector_on_first_search`)
4. Lowering the sensitive flag as an editor → refused, and the screen doesn't offer it. (T2 tour + existing API test)
5. Delete with a wrong name → nothing deleted. (T2 tour)

### Task 1: API - page vectors, search, small fixes
**Files:** migration `apps/api/alembic/versions/b7d3f9a1c4e2_page_vectors.py`; `app/models.py`
(`KnowledgePageVersionRecord.embedding`); `app/services/knowledge.py` (`approve_page`, `search`, `import_okf`);
`app/routes/knowledge.py` (limit); `app/services/registry.py` (workspace filter); tests `tests/test_knowledge_pages_meaning.py`.
- [ ] Failing tests: `test_pages_found_by_meaning` (fake embedder maps "book a scan" ≈ "Imaging appointments" page);
  `test_vector_follows_the_approved_version`; `test_old_pages_get_a_vector_on_first_search`;
  `test_non_numeric_limit_is_a_422`; `test_reimporting_an_unchanged_bundle_changes_nothing`;
  `test_agent_card_names_only_its_workspaces_knowledge`.
- [ ] Implement; full API suite; commit `feat(knowledge): pages found by meaning; review fixes`.

### Task 2: Web - Settings tab, export refusal
**Files:** `apps/web/app/knowledge/[id]/page.tsx` (+ a `settings.tsx` component), `lib/api.ts`.
- [ ] Settings tab: name, description, sensitive (disabled with a note for non-reviewers when on), Save; Delete
  section needing the exact name. Export: fetch first, show the error text on refusal, else download.
- [ ] tsc, build, tour (rename, sensitive on, wrong-name delete refused, right-name delete; 390 px). Commit.

### Task 3: Docs and final review
- [ ] Project doc; fresh reviewer; fixes RED→GREEN; ledger.
