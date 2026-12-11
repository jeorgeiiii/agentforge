"""Knowledge (slice 1): OKF pages reviewed before agents use them, and documents searched with citations (PRD B-11)."""
import math

from app.services import embeddings, permissions


def test_knowledge_permission_keys():
    assert permissions.role_has(None, "viewer", "build.knowledge.view")
    assert permissions.role_has(None, "editor", "build.knowledge.edit")
    assert not permissions.role_has(None, "editor", "build.knowledge.review")
    assert permissions.role_has(None, "owner", "build.knowledge.review")


def test_hash_embedder_is_deterministic_and_unit_length():
    a, b = embeddings.embed(["Medicare patients need a referral letter"]) * 2
    assert a == embeddings.embed(["Medicare patients need a referral letter"])[0]
    assert len(a) == embeddings.DIMENSIONS == 384
    assert math.isclose(sum(x * x for x in a), 1.0, rel_tol=1e-6)


def test_similar_texts_score_higher():
    q, near, far = embeddings.embed(["referral letter for medicare", "Medicare needs a referral letter",
                                     "The parking lot closes at nine"])
    assert embeddings.cosine(q, near) > embeddings.cosine(q, far)


# ----------------------------------------------------------------- Task 2: bases, pages, review, OKF
import io  # noqa: E402
import zipfile  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import KnowledgeBaseRecord  # noqa: E402
from app.services import knowledge  # noqa: E402

from .test_api import _headers, _signup  # noqa: E402


def _team(client, prefix, *roles):
    owner = _signup(client, f"{prefix}-owner@example.com")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    people = {}
    for role in roles:
        token = _signup(client, f"{prefix}-{role}@example.com")
        uid = client.get("/auth/me", headers=_headers(token)).json()["id"]
        client.post(f"/workspaces/{ws}/members", json={"user_id": uid, "role": role}, headers=_headers(owner))
        people[role] = token
    return ws, owner, people


def _kb(client, token, ws, name="Clinic policies", sensitive=False):
    r = client.post(f"/workspaces/{ws}/knowledge", json={"name": name, "sensitive": sensitive}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _page(client, token, kb, title="New Medicare patients", body="Bring the referral letter and the Medicare card."):
    r = client.post(f"/knowledge/{kb}/pages", json={"title": title, "type": "policy", "body": body}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()


def _agent_bodies(kb_id):
    with SessionLocal() as db:
        return [p["text"] for p in knowledge.agent_pages(db, db.get(KnowledgeBaseRecord, kb_id))]


def test_pages_need_review_before_agents_see_them(client):
    ws, owner, people = _team(client, "kn-review", "editor")
    kb = _kb(client, people["editor"], ws)
    page = _page(client, people["editor"], kb)
    assert page["status"] == "draft" and page["version"] == 1 and page["slug"] == "new-medicare-patients"
    assert _agent_bodies(kb) == []
    assert client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(owner)).status_code == 200
    assert _agent_bodies(kb) == ["Bring the referral letter and the Medicare card."]


def test_edit_after_approval_keeps_the_approved_version_live(client):
    ws, owner, _ = _team(client, "kn-live")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb)
    client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(owner))
    edited = client.put(f"/knowledge/{kb}/pages/{page['id']}", json={"title": page["title"], "type": "policy",
                        "body": "UNREVIEWED CHANGE"}, headers=_headers(owner)).json()
    assert edited["status"] == "draft" and edited["version"] == 2 and edited["approved_version"] == 1
    assert _agent_bodies(kb) == ["Bring the referral letter and the Medicare card."]
    versions = client.get(f"/knowledge/{kb}/pages/{page['id']}/versions", headers=_headers(owner)).json()
    assert [v["version"] for v in versions] == [2, 1]


def test_only_reviewers_approve(client):
    ws, owner, people = _team(client, "kn-approve", "editor", "viewer")
    kb = _kb(client, owner, ws)
    page = _page(client, people["editor"], kb)
    assert client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(people["editor"])).status_code == 403
    assert client.post(f"/knowledge/{kb}/pages", json={"title": "x", "type": "note", "body": ""},
                       headers=_headers(people["viewer"])).status_code == 403
    assert client.get(f"/knowledge/{kb}/pages", headers=_headers(people["viewer"])).status_code == 200


def _zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


def test_okf_export_and_import_round_trip(client):
    ws, owner, _ = _team(client, "kn-okf")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb)
    client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(owner))
    _page(client, owner, kb, title="Draft only", body="not exported")
    r = client.get(f"/knowledge/{kb}/export.okf.zip", headers=_headers(owner))
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    files = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
    assert "pages/new-medicare-patients.md" in files and "index.md" in files
    assert not any("draft-only" in f for f in files)
    text = zipfile.ZipFile(io.BytesIO(r.content)).read("pages/new-medicare-patients.md").decode()
    assert text.startswith("---\n") and "type: policy" in text and "Bring the referral letter" in text
    other = _kb(client, owner, ws, "Copy")
    imported = client.post(f"/knowledge/{other}/import", files={"file": ("b.zip", r.content, "application/zip")},
                           headers=_headers(owner)).json()
    assert imported["created"] == 1 and imported["problems"] == []
    pages = client.get(f"/knowledge/{other}/pages", headers=_headers(owner)).json()
    assert pages[0]["status"] == "draft"  # imported pages are reviewed again here


def test_okf_import_reports_bad_files(client):
    ws, owner, _ = _team(client, "kn-badokf")
    kb = _kb(client, owner, ws)
    bundle = _zip({"pages/good.md": "---\ntype: policy\ntitle: Good\n---\nFine.",
                   "pages/no-type.md": "---\ntitle: Missing type\n---\nx",
                   "pages/bad-yaml.md": "---\ntype: [unclosed\n---\nx",
                   "other/good.md": "---\ntype: note\n---\nsame slug again"})
    r = client.post(f"/knowledge/{kb}/import", files={"file": ("b.zip", bundle, "application/zip")}, headers=_headers(owner))
    body = r.json()
    assert body["created"] == 1
    reasons = {p["file"]: p["reason"] for p in body["problems"]}
    assert "type" in reasons["pages/no-type.md"] and "frontmatter" in reasons["pages/bad-yaml.md"].lower()
    duplicates = [f for f, why in reasons.items() if f.endswith("good.md") and "Same page name" in why]
    assert len(duplicates) == 1  # the two good.md files collide; the first one (alphabetically) wins


def test_knowledge_bases_are_workspace_scoped(client):
    ws, owner, _ = _team(client, "kn-scope")
    kb = _kb(client, owner, ws)
    outsider = _signup(client, "kn-scope-outsider@example.com")
    assert client.get(f"/knowledge/{kb}", headers=_headers(outsider)).status_code == 404
    assert client.get(f"/knowledge/{kb}/pages", headers=_headers(outsider)).status_code == 404


# ----------------------------------------------------------------- Task 3: documents and search
def _pdf(pages):
    """A tiny PDF with one line of text per page; None makes an image-only (scanned) page."""
    objs, kids = [], []
    font = 3
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(None)  # pages, filled below
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for text in pages:
        stream = b"" if text is None else f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        content = len(objs)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content} 0 R "
                    f"/Resources << /Font << /F1 {font} 0 R >> >> >>".encode())
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return bytes(out)


def _upload(client, token, kb, name, data, mime):
    return client.post(f"/knowledge/{kb}/documents", files={"file": (name, data, mime)}, headers=_headers(token))


def test_text_and_pdf_documents_are_indexed_with_page_numbers(client):
    ws, owner, _ = _team(client, "kn-docs")
    kb = _kb(client, owner, ws)
    r = _upload(client, owner, kb, "intake.pdf", _pdf(["Front desk opens at eight", "Bring the insurance card"]),
                "application/pdf")
    assert r.status_code == 201, r.text
    client.post(f"/knowledge/{kb}/documents/{r.json()['id']}/approve", headers=_headers(owner))
    docs = client.get(f"/knowledge/{kb}/documents", headers=_headers(owner)).json()
    assert docs[0]["status"] == "ready" and docs[0]["pages"] == 2 and docs[0]["chunks"] >= 2
    hits = client.post(f"/knowledge/{kb}/search", json={"query": "insurance card"}, headers=_headers(owner)).json()
    assert hits["passages"][0]["page"] == 2 and hits["passages"][0]["document"] == "intake.pdf"
    txt = _upload(client, owner, kb, "faq.txt", b"Parking is behind the clinic.", "text/plain")
    assert txt.status_code == 201


def test_scanned_pages_are_reported_not_read(client):
    ws, owner, _ = _team(client, "kn-scan")
    kb = _kb(client, owner, ws)
    _upload(client, owner, kb, "fax.pdf", _pdf(["Referral from Dr Rao", None]), "application/pdf")
    doc = client.get(f"/knowledge/{kb}/documents", headers=_headers(owner)).json()[0]
    assert doc["status"] == "ready" and any("page 2" in w and "OCR" in w for w in doc["warnings"])


def test_search_returns_pages_first_then_passages_with_citations(client):
    ws, owner, _ = _team(client, "kn-search")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb, title="Medicare referrals", body="Medicare patients need a referral letter.")
    client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(owner))
    _page(client, owner, kb, title="Medicare draft", body="Unreviewed medicare text")
    form = _upload(client, owner, kb, "old-form.txt", b"Medicare referral form 12B must be signed.", "text/plain").json()
    client.post(f"/knowledge/{kb}/documents/{form['id']}/approve", headers=_headers(owner))
    hits = client.post(f"/knowledge/{kb}/search", json={"query": "medicare referral"}, headers=_headers(owner)).json()
    assert [p["title"] for p in hits["pages"]] == ["Medicare referrals"] and hits["pages"][0]["version"] == 1
    assert hits["passages"][0]["document"] == "old-form.txt" and "12B" in hits["passages"][0]["text"]


def test_deleting_a_document_removes_its_passages(client):
    ws, owner, _ = _team(client, "kn-del")
    kb = _kb(client, owner, ws)
    doc = _upload(client, owner, kb, "x.txt", b"Unique zebra protocol.", "text/plain").json()
    client.post(f"/knowledge/{kb}/documents/{doc['id']}/approve", headers=_headers(owner))
    assert client.post(f"/knowledge/{kb}/search", json={"query": "zebra"}, headers=_headers(owner)).json()["passages"]
    assert client.delete(f"/knowledge/{kb}/documents/{doc['id']}", headers=_headers(owner)).status_code == 204
    assert client.post(f"/knowledge/{kb}/search", json={"query": "zebra"}, headers=_headers(owner)).json()["passages"] == []


def test_viewer_can_search_but_not_upload(client):
    ws, owner, people = _team(client, "kn-viewer", "viewer")
    kb = _kb(client, owner, ws)
    assert _upload(client, people["viewer"], kb, "x.txt", b"hello", "text/plain").status_code == 403
    assert client.post(f"/knowledge/{kb}/search", json={"query": "x"}, headers=_headers(people["viewer"])).status_code == 200


# ----------------------------------------------------------------- Task 4: the Knowledge block
from app.models import GraphRecord, RunRecord  # noqa: E402

INTERNAL = {"X-Internal-Token": "test-internal-token"}


def _run_in(ws, wid):
    with SessionLocal() as db:
        graph = GraphRecord(name="g", definition={"nodes": [], "edges": []}, workspace_id=ws)
        db.add(graph)
        db.flush()
        db.add(RunRecord(graph_id=graph.id, workflow_id=wid, status="running", input={}, trigger_kind="manual"))
        db.commit()


def test_internal_search_is_scoped_to_the_runs_workspace(client):
    ws, owner, _ = _team(client, "kn-internal")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb, title="Medicare referrals", body="Medicare needs a referral letter.")
    client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(owner))
    _run_in(ws, "kn-run-mine")
    other = _signup(client, "kn-internal-other@example.com")
    other_ws = client.get("/workspaces", headers=_headers(other)).json()[0]["id"]
    _run_in(other_ws, "kn-run-other")
    ok = client.post(f"/internal/knowledge/{kb}/search?workflow_id=kn-run-mine", json={"query": "medicare referral"},
                     headers=INTERNAL)
    assert ok.status_code == 200 and ok.json()["pages"][0]["title"] == "Medicare referrals"
    assert client.post(f"/internal/knowledge/{kb}/search?workflow_id=kn-run-other", json={"query": "medicare"},
                       headers=INTERNAL).status_code == 403
    assert client.post(f"/internal/knowledge/{kb}/search?workflow_id=kn-run-mine", json={"query": "x"}).status_code in (401, 403)


def _knowledge_graph(client, token, ws, kb, credential_id=None):
    nodes = [{"id": "start", "type": "start", "config": {}},
             {"id": "kn", "type": "knowledge", "config": {"knowledge_base_id": kb, "query": "{{ input.question }}"}},
             {"id": "end", "type": "end", "config": {}}]
    edges = [{"source": "start", "target": "kn"}, {"source": "kn", "target": "end"}]
    if credential_id:
        nodes.insert(2, {"id": "ai", "type": "llm", "config": {"prompt": "Answer from {{ nodes.kn.text }}",
                                                               "model": "gpt-x", "credential_id": credential_id}})
        edges = [{"source": "start", "target": "kn"}, {"source": "kn", "target": "ai"}, {"source": "ai", "target": "end"}]
    r = client.post("/graphs", json={"name": "Ask policies", "workspace_id": ws,
                                     "definition": {"nodes": nodes, "edges": edges}}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_sensitive_knowledge_needs_a_covered_ai_key(client):
    ws, owner, _ = _team(client, "kn-sensitive")
    kb = _kb(client, owner, ws, sensitive=True)
    key = client.post("/credentials", json={"name": "plain key", "type": "api_key", "workspace_id": ws,
                                             "data": {"api_key": "sk-test-123456789"}}, headers=_headers(owner))
    assert key.status_code in (200, 201), key.text
    gid = _knowledge_graph(client, owner, ws, kb, key.json()["id"])
    r = client.post(f"/graphs/{gid}/runs", json={"input": {"question": "x"}}, headers=_headers(owner))
    assert r.status_code == 422 and "sensitive" in r.json()["detail"] and "Clinic policies" in r.json()["detail"]


def test_agent_card_lists_the_knowledge_base(client):
    ws, owner, _ = _team(client, "kn-card")
    kb = _kb(client, owner, ws)
    gid = _knowledge_graph(client, owner, ws, kb)
    card = client.get(f"/graphs/{gid}/card", headers=_headers(owner)).json()
    assert {"kind": "knowledge", "name": "Clinic policies", "access": "read", "id": kb} in card["data_scope"]


# ----------------------------------------------------------------- final review fixes
from app.models import FileRecord, KnowledgeChunkRecord, KnowledgeDocumentRecord, KnowledgePageRecord  # noqa: E402


def test_deleting_a_document_deletes_its_stored_file(client):
    ws, owner, _ = _team(client, "kn-fdel")
    kb = _kb(client, owner, ws)
    doc = _upload(client, owner, kb, "referral.txt", b"Referral for a patient.", "text/plain").json()
    client.delete(f"/knowledge/{kb}/documents/{doc['id']}", headers=_headers(owner))
    with SessionLocal() as db:
        assert db.get(FileRecord, doc["file_id"]) is None


def test_knowledge_originals_are_not_in_the_general_files_list(client):
    ws, owner, _ = _team(client, "kn-fhide")
    kb = _kb(client, owner, ws)
    doc = _upload(client, owner, kb, "referral.txt", b"Referral for a patient.", "text/plain").json()
    listed = client.get(f"/files?workspace_id={ws}", headers=_headers(owner)).json()
    assert doc["file_id"] not in [f["id"] for f in listed]
    assert client.get(f"/files/{doc['file_id']}", headers=_headers(owner)).status_code == 404
    assert client.delete(f"/files/{doc['file_id']}", headers=_headers(owner)).status_code == 404


def test_deleting_a_knowledge_base_purges_its_content(client):
    ws, owner, _ = _team(client, "kn-kbdel")
    kb = _kb(client, owner, ws)
    _page(client, owner, kb)
    doc = _upload(client, owner, kb, "x.txt", b"Unique zebra protocol.", "text/plain").json()
    assert client.delete(f"/knowledge/{kb}", headers=_headers(owner)).status_code == 204
    with SessionLocal() as db:
        assert db.get(FileRecord, doc["file_id"]) is None
        assert db.query(KnowledgeDocumentRecord).filter_by(kb_id=kb).count() == 0
        assert db.query(KnowledgeChunkRecord).filter_by(kb_id=kb).count() == 0
        assert db.query(KnowledgePageRecord).filter_by(kb_id=kb).count() == 0


def test_approve_needs_the_version_the_reviewer_read(client):
    ws, owner, _ = _team(client, "kn-stale")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb)
    client.put(f"/knowledge/{kb}/pages/{page['id']}", json={"title": page["title"], "type": "policy", "body": "v2 text"},
               headers=_headers(owner))
    stale = client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(owner))
    assert stale.status_code == 409 and "version 2" in stale.json()["detail"]
    assert client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", headers=_headers(owner)).status_code == 422
    assert _agent_bodies(kb) == []
    ok = client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 2}, headers=_headers(owner))
    assert ok.status_code == 200 and _agent_bodies(kb) == ["v2 text"]


def test_saving_without_meta_keeps_existing_meta(client):
    ws, owner, _ = _team(client, "kn-meta")
    kb = _kb(client, owner, ws)
    page = client.post(f"/knowledge/{kb}/pages", json={"title": "P", "type": "policy", "body": "b",
                                                      "meta": {"owner": "Front desk"}}, headers=_headers(owner)).json()
    saved = client.put(f"/knowledge/{kb}/pages/{page['id']}", json={"title": "P", "type": "policy", "body": "c"},
                       headers=_headers(owner)).json()
    assert saved["meta"] == {"owner": "Front desk"}


def test_a_reviewer_can_retire_a_page(client):
    ws, owner, people = _team(client, "kn-retire", "editor")
    kb = _kb(client, owner, ws)
    page = _page(client, owner, kb)
    client.post(f"/knowledge/{kb}/pages/{page['id']}/approve", json={"version": 1}, headers=_headers(owner))
    assert client.delete(f"/knowledge/{kb}/pages/{page['id']}", headers=_headers(people["editor"])).status_code == 403
    assert client.delete(f"/knowledge/{kb}/pages/{page['id']}", headers=_headers(owner)).status_code == 204
    assert _agent_bodies(kb) == []
    assert client.get(f"/knowledge/{kb}/pages/{page['id']}", headers=_headers(owner)).status_code == 404


def test_okf_import_accepts_dates_and_a_byte_order_mark(client):
    ws, owner, _ = _team(client, "kn-dates")
    kb = _kb(client, owner, ws)
    bundle = _zip({"pages/a.md": "﻿---\ntype: policy\ntitle: A\nupdated: 2026-11-15\n---\nText."})
    r = client.post(f"/knowledge/{kb}/import", files={"file": ("b.zip", bundle, "application/zip")}, headers=_headers(owner))
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 1 and r.json()["problems"] == []
    pid = client.get(f"/knowledge/{kb}/pages", headers=_headers(owner)).json()[0]["id"]
    assert client.get(f"/knowledge/{kb}/pages/{pid}", headers=_headers(owner)).json()["meta"] == {"updated": "2026-11-15"}


def test_okf_import_refuses_a_zip_bomb(client):
    ws, owner, _ = _team(client, "kn-bomb")
    kb = _kb(client, owner, ws)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pages/big.md", "---\ntype: policy\n---\n" + "a" * 60_000_000)
    r = client.post(f"/knowledge/{kb}/import", files={"file": ("b.zip", buf.getvalue(), "application/zip")},
                    headers=_headers(owner))
    assert r.status_code == 422 and "too large" in r.json()["detail"]


def test_docx_zip_bomb_fails_the_document_not_the_server(client):
    from app.services.knowledge_text import extract_pages
    import pytest
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "<w:document>" + "a" * 60_000_000 + "</w:document>")
    with pytest.raises(ValueError, match="too large"):
        extract_pages(buf.getvalue(), "x.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def test_documents_left_queued_by_a_restart_are_marked_failed(client):
    ws, owner, _ = _team(client, "kn-stuck")
    kb = _kb(client, owner, ws)
    with SessionLocal() as db:
        doc = KnowledgeDocumentRecord(kb_id=kb, file_id="missing", name="stuck.txt", status="queued", warnings=[])
        db.add(doc)
        db.commit()
        doc_id = doc.id
        assert knowledge.fail_interrupted_documents(db, older_than_minutes=0) >= 1
        doc = db.get(KnowledgeDocumentRecord, doc_id)
        assert doc.status == "failed" and "interrupted" in doc.error


def test_indexing_a_document_deleted_meanwhile_does_not_crash(client):
    with SessionLocal() as db:
        knowledge.index_document(db, 987654)  # gone: nothing to do, no error


def test_non_numeric_knowledge_base_id_is_rejected_when_saving(client):
    ws, owner, _ = _team(client, "kn-expr")
    nodes = [{"id": "start", "type": "start", "config": {}},
             {"id": "kn", "type": "knowledge", "config": {"knowledge_base_id": "{{ input.kb }}", "query": "x"}},
             {"id": "end", "type": "end", "config": {}}]
    r = client.post("/graphs", json={"name": "g", "workspace_id": ws, "definition": {
        "nodes": nodes, "edges": [{"source": "start", "target": "kn"}, {"source": "kn", "target": "end"}]}},
        headers=_headers(owner))
    assert r.status_code == 422 and "knowledge base" in r.text.lower()


# ----------------------------------------------------------------- documents need review too
def _approve_doc(client, token, kb, doc_id):
    return client.post(f"/knowledge/{kb}/documents/{doc_id}/approve", headers=_headers(token))


def test_documents_wait_for_review_before_agents_see_them(client):
    ws, owner, people = _team(client, "kn-docreview", "editor")
    kb = _kb(client, owner, ws)
    doc = _upload(client, people["editor"], kb, "memo.txt", b"Unique walrus procedure.", "text/plain").json()
    listed = client.get(f"/knowledge/{kb}/documents", headers=_headers(owner)).json()[0]
    assert listed["status"] == "ready" and listed["approved_at"] is None
    assert client.post(f"/knowledge/{kb}/search", json={"query": "walrus"}, headers=_headers(owner)).json()["passages"] == []
    assert _approve_doc(client, people["editor"], kb, doc["id"]).status_code == 403
    ok = _approve_doc(client, owner, kb, doc["id"])
    assert ok.status_code == 200 and ok.json()["approved_at"] and ok.json()["approved_by"]
    hits = client.post(f"/knowledge/{kb}/search", json={"query": "walrus"}, headers=_headers(owner)).json()["passages"]
    assert hits and hits[0]["document"] == "memo.txt"


def test_only_a_read_document_can_be_approved(client):
    ws, owner, _ = _team(client, "kn-docfail", )
    kb = _kb(client, owner, ws)
    with SessionLocal() as db:
        doc = KnowledgeDocumentRecord(kb_id=kb, file_id="none", name="broken.pdf", status="failed", warnings=[])
        db.add(doc)
        db.commit()
        doc_id = doc.id
    r = _approve_doc(client, owner, kb, doc_id)
    assert r.status_code == 409 and "read" in r.json()["detail"]


def test_approving_a_document_of_another_knowledge_base_is_not_found(client):
    ws, owner, _ = _team(client, "kn-docother")
    kb, other = _kb(client, owner, ws), _kb(client, owner, ws, "Other")
    doc = _upload(client, owner, kb, "x.txt", b"text", "text/plain").json()
    assert _approve_doc(client, owner, other, doc["id"]).status_code == 404


# ----------------------------------------------------------------- ontology slice 3b: ontology into a knowledge base
def test_the_ontology_imports_into_a_knowledge_base_as_drafts(client):
    ws, owner, people = _team(client, "kn-onto", "editor")
    kb = _kb(client, owner, ws)
    r = client.post(f"/knowledge/{kb}/import-ontology", headers=_headers(owner))
    assert r.status_code == 200, r.text
    assert r.json()["created"] >= 38 and r.json()["problems"] == []
    pages = {p["slug"]: p for p in client.get(f"/knowledge/{kb}/pages", headers=_headers(owner)).json()}
    assert pages["patient"]["status"] == "draft" and pages["patient"]["type"] == "object_type"
    viewer_kb = client.post(f"/knowledge/{kb}/import-ontology", headers=_headers(people["editor"]))
    assert viewer_kb.status_code == 200  # editors may (knowledge edit + ontology view)


def test_local_model_uses_the_configured_cache_folder(monkeypatch, tmp_path):
    """Deployments keep the downloaded model in a volume, so a rebuild doesn't download it again."""
    import sys
    import types

    from app.config import get_settings

    seen = {}

    class FakeModel:
        def __init__(self, model_name, cache_dir=None):
            seen.update(model_name=model_name, cache_dir=cache_dir)

    monkeypatch.setitem(sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=FakeModel))
    monkeypatch.setattr(embeddings, "_model", None)
    monkeypatch.setattr(get_settings(), "knowledge_model_cache_dir", str(tmp_path))
    embeddings._local_model()
    assert seen["cache_dir"] == str(tmp_path)
    monkeypatch.setattr(embeddings, "_model", None)


def test_settings_files_work_in_a_shallow_container_folder():
    """In Docker the API lives at /app/app: there is no repo root two levels up, and that must not crash."""
    from pathlib import Path

    from app.config import env_files

    assert env_files(Path("/app")) == (Path("/app/.env"),)
    assert env_files(Path("/repo/apps/api")) == (Path("/repo/.env"), Path("/repo/apps/api/.env"))
