# Knowledge (slice 1): OKF pages and document RAG Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Workspaces get knowledge bases: curated pages (OKF, reviewed before agents use them) and uploaded documents (split, embedded locally, searchable); a Knowledge block lets agents answer with citations.

**Architecture:** New tables for knowledge bases, pages (with versions), documents and chunks. Embeddings come from a local model (fastembed, `BAAI/bge-small-en-v1.5`, 384 dimensions) inside the API process; tests and air-gapped development use a deterministic hashing embedder (`KNOWLEDGE_EMBEDDINGS=hash`). Vectors are stored as JSON and compared in process (numpy when present); pgvector comes with the Postgres image change in slice 2. The worker's Knowledge block calls an internal, run-scoped search endpoint.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, fastembed, pypdf, PyYAML; Temporal worker; Next.js.

**Spec:** `docs/superpowers/specs/2026-11-15-data-stores-knowledge-ontology-design.md` (slice 1; decisions: local embeddings, knowledge first).

## Global Constraints

- No document or page text leaves the deployment to build embeddings (local model only).
- Agents use **approved** pages only; drafts are visible to editors, never to agents.
- Every answer from the Knowledge block carries citations: page title and version, or document name, page number and passage.
- Permission keys: `build.knowledge.view` (viewer, editor), `build.knowledge.edit` (editor), `build.knowledge.review` (owners only by default). Knowledge bases belong to one workspace; a run may search only knowledge bases of its own workspace.
- A knowledge base marked sensitive counts as sensitive data in `check_sensitive_data` (its AI blocks need a provider with a data agreement).
- Audit: `knowledge.page_save`, `knowledge.page_approve`, `knowledge.document_add`, `knowledge.import`, `knowledge.search` (ids and counts, never the question or passages).
- OKF bundle: a zip of Markdown files with YAML frontmatter; `type` is the one mandatory field; export writes `pages/<slug>.md` for approved pages plus `index.md`.
- Limits: 20 MB per document; 400 pages per document; chunks of about 900 characters with 150 overlap; 8 results per search by default (max 20).
- Every new route is covered by `tests/test_route_security.py` (no edits needed unless it is public).

## Review Focus

1. A page edited after approval: agents keep getting the approved version until the edit is approved (test in Task 2).
2. A workflow from workspace A searches workspace B's knowledge base through the internal endpoint: refused (test in Task 4).
3. A scanned PDF page with no text layer: recorded as "needs OCR, not read", the rest of the document still indexed (test in Task 3).
4. An OKF import with a page missing `type`, a duplicate slug or YAML that does not parse: the import reports each problem and creates nothing for that file (test in Task 2).
5. A knowledge base with sensitive documents used by an agent whose AI key has no data agreement: the run is refused before it starts (test in Task 4).

---

### Task 1: Tables, permission keys, embedder

**Files:** Modify `apps/api/app/models.py`, `apps/api/app/services/permissions.py`, `apps/api/pyproject.toml` (fastembed, pypdf, pyyaml), `apps/api/tests/conftest.py` (`KNOWLEDGE_EMBEDDINGS=hash`); Create `apps/api/app/services/embeddings.py`, migration `20261115_b9d4f7c1e3a8_knowledge.py` (revises `a8c3e6b0d2f7`); Test `apps/api/tests/test_knowledge.py`.

**Interfaces:** `KnowledgeBaseRecord(id, workspace_id, name, description, sensitive, created_by, created_at, updated_at, deleted_at)`; `KnowledgePageRecord(id, kb_id, slug, type, title, body, meta JSON, status draft|approved, version, approved_version, approved_body, approved_meta, approved_by, approved_at, updated_by, updated_at)`; `KnowledgePageVersionRecord(page_id, version, title, type, body, meta, created_by, created_at)`; `KnowledgeDocumentRecord(id, kb_id, file_id, name, status queued|ready|failed, pages, chunks, warnings JSON, error, created_by, created_at)`; `KnowledgeChunkRecord(id, kb_id, document_id, page_no, ordinal, text, embedding JSON)`. `embeddings.embed(texts: list[str]) -> list[list[float]]` (unit length, 384), `embeddings.model_name() -> str`.

- [ ] Tests: `test_knowledge_permission_keys`, `test_hash_embedder_is_deterministic_and_unit_length`, `test_similar_texts_score_higher`.
- [ ] Implement; full suite green; commit.

### Task 2: Knowledge bases, pages, review, OKF import and export

**Files:** Create `apps/api/app/services/knowledge.py`, `apps/api/app/routes/knowledge.py`; Modify `apps/api/app/main.py`, `apps/api/app/services/editions.py` (`/knowledge` routes in the Agentic AI platform module); Test `apps/api/tests/test_knowledge.py`.

**Interfaces:** `GET/POST /workspaces/{ws}/knowledge`, `GET/PATCH/DELETE /knowledge/{kb_id}`, `GET/POST /knowledge/{kb_id}/pages`, `GET/PUT /knowledge/{kb_id}/pages/{page_id}`, `POST /knowledge/{kb_id}/pages/{page_id}/approve`, `GET /knowledge/{kb_id}/pages/{page_id}/versions`, `GET /knowledge/{kb_id}/export.okf.zip`, `POST /knowledge/{kb_id}/import` (multipart zip) → `{"created", "updated", "problems": [{"file", "reason"}]}`.

- [ ] Tests: `test_pages_need_review_before_agents_see_them`, `test_edit_after_approval_keeps_the_approved_version_live`, `test_only_reviewers_approve`, `test_okf_export_and_import_round_trip`, `test_okf_import_reports_bad_files`, `test_knowledge_bases_are_workspace_scoped`.
- [ ] Implement; full suite green; commit.

### Task 3: Documents and search

**Files:** Modify `apps/api/app/services/knowledge.py`, `apps/api/app/routes/knowledge.py`; Create `apps/api/app/services/knowledge_text.py` (PDF, DOCX, text to pages; chunking); Test `apps/api/tests/test_knowledge.py`.

**Interfaces:** `POST /knowledge/{kb_id}/documents` (multipart file) → document (status queued; indexed in a background task); `GET /knowledge/{kb_id}/documents`, `DELETE /knowledge/{kb_id}/documents/{doc_id}`; `POST /knowledge/{kb_id}/search` `{"query", "limit"}` → `{"pages": [{"page_id","title","version","type","text"}], "passages": [{"document_id","document","page","text","score"}]}`. `knowledge.search(db, kb, query, limit) -> dict` shared with Task 4.

- [ ] Tests: `test_text_and_pdf_documents_are_indexed_with_page_numbers`, `test_scanned_pages_are_reported_not_read`, `test_search_returns_pages_first_then_passages_with_citations`, `test_deleting_a_document_removes_its_passages`, `test_viewer_can_search_but_not_upload`.
- [ ] Implement; full suite green; commit.

### Task 4: The Knowledge block

**Files:** Modify `apps/core/agentforge_core/data_blocks.py` (spec `knowledge`: `knowledge_base_id` required, `query` string required, `limit` 1–20), `apps/worker/activities.py` (executor calling `POST /internal/knowledge/{kb_id}/search?workflow_id=`), `apps/api/app/routes/knowledge.py` (internal route), `apps/api/app/services/sensitive.py`, `apps/api/app/services/registry.py` (cards list knowledge bases in the data scope); Tests `apps/api/tests/test_knowledge.py`, `apps/worker/tests/test_knowledge_node.py`, `apps/core/tests` as needed.

- [ ] Tests: `test_internal_search_is_scoped_to_the_runs_workspace`, `test_sensitive_knowledge_needs_a_covered_ai_key`, `test_agent_card_lists_the_knowledge_base`, worker `test_knowledge_block_returns_citations`.
- [ ] Implement; API, core and worker suites green; commit.

### Task 5: Web: Build > Knowledge

**Files:** Create `apps/web/app/knowledge/page.tsx`, `apps/web/app/knowledge/[id]/page.tsx`; Modify `apps/web/lib/api.ts`, `apps/web/components/app-shell.tsx` (menu item under Build, perm `build.knowledge.view`), `apps/web/lib/modules.tsx`, `apps/web/app/material.css`.

- [ ] Knowledge list with New; a knowledge base page with tabs Pages (list with status chips; editor with title, type, Markdown body; Save draft; Approve for reviewers; version history), Documents (upload, status, warnings, delete), Ask (try a question; shows pages and passages with citations), Import and Export OKF.
- [ ] `tsc`, `next build`; Playwright tour (create a base, write and approve a policy page, upload a text document, ask a question and see both citations); 390 px; no console errors. Commit; update `claude/next-steps.md`.
