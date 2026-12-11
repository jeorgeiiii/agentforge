"""Knowledge bases (PRD B-11): curated pages (OKF) and documents (RAG), searched with citations.

Pages follow a review flow: every save is a new version and a draft; agents read only the approved copy
(approved_* columns), so an edit never reaches agents until a reviewer approves it.
OKF bundle: a zip of Markdown files with YAML frontmatter; `type` is the one mandatory field.
"""

from __future__ import annotations

import io
import json
import re
import logging
import zipfile
from typing import Any

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (KnowledgeBaseRecord, KnowledgeChunkRecord, KnowledgeDocumentRecord, KnowledgePageRecord,
                      KnowledgePageVersionRecord, UserRecord)
from .authz import get_user_role_in_workspace
from .common import NotFound, ServiceError, now_utc
from .permissions import require

MAX_BODY = 100_000
MAX_IMPORT_FILES = 500
MAX_IMPORT_MEMBER = 2 * 1024 * 1024  # one page file, unpacked
MAX_IMPORT_TOTAL = 50 * 1024 * 1024  # the whole bundle, unpacked
MAX_META = 20_000  # frontmatter, as JSON
TYPE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_ -]{0,59}$")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:120] or "page"


# ------------------------------------------------------------------ knowledge bases

def kb_to_dict(db: Session, kb: KnowledgeBaseRecord) -> dict[str, Any]:
    pages = db.scalar(select(func.count(KnowledgePageRecord.id)).where(KnowledgePageRecord.kb_id == kb.id)) or 0
    approved = db.scalar(select(func.count(KnowledgePageRecord.id)).where(
        KnowledgePageRecord.kb_id == kb.id, KnowledgePageRecord.approved_version.is_not(None))) or 0
    documents = db.scalar(select(func.count(KnowledgeDocumentRecord.id))
                          .where(KnowledgeDocumentRecord.kb_id == kb.id)) or 0
    return {"id": kb.id, "workspace_id": kb.workspace_id, "name": kb.name, "description": kb.description,
            "sensitive": kb.sensitive, "pages": pages, "approved_pages": approved, "documents": documents,
            "updated_at": kb.updated_at}


def load_kb(db: Session, user_id: int | None, kb_id: int, key: str = "build.knowledge.view") -> KnowledgeBaseRecord:
    kb = db.get(KnowledgeBaseRecord, kb_id)
    if kb is None or kb.deleted_at is not None or get_user_role_in_workspace(db, user_id, kb.workspace_id) is None:
        raise NotFound("Knowledge base not found.")
    require(db, user_id, kb.workspace_id, key)
    return kb


def list_kbs(db: Session, user_id: int | None, workspace_id: int) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "build.knowledge.view")
    rows = db.scalars(select(KnowledgeBaseRecord).where(KnowledgeBaseRecord.workspace_id == workspace_id,
                                                        KnowledgeBaseRecord.deleted_at.is_(None))
                      .order_by(KnowledgeBaseRecord.name))
    return [kb_to_dict(db, kb) for kb in rows]


def create_kb(db: Session, user_id: int | None, workspace_id: int, data: dict[str, Any]) -> KnowledgeBaseRecord:
    require(db, user_id, workspace_id, "build.knowledge.edit")
    name = str(data.get("name") or "").strip()[:200]
    if not name:
        raise ServiceError("Give the knowledge base a name.", 422)
    kb = KnowledgeBaseRecord(workspace_id=workspace_id, name=name, description=str(data.get("description") or "")[:2000],
                             sensitive=bool(data.get("sensitive")), created_by=user_id)
    db.add(kb)
    db.commit()
    db.refresh(kb)
    return kb


def update_kb(db: Session, user_id: int | None, kb_id: int, data: dict[str, Any]) -> KnowledgeBaseRecord:
    kb = load_kb(db, user_id, kb_id, "build.knowledge.edit")
    if "name" in data and str(data["name"]).strip():
        kb.name = str(data["name"]).strip()[:200]
    if "description" in data:
        kb.description = str(data["description"] or "")[:2000]
    if "sensitive" in data:
        if not data["sensitive"] and kb.sensitive:  # lowering protection is a review decision
            require(db, user_id, kb.workspace_id, "build.knowledge.review")
        kb.sensitive = bool(data["sensitive"])
    db.commit()
    db.refresh(kb)
    return kb


def delete_kb(db: Session, user_id: int | None, kb_id: int) -> KnowledgeBaseRecord:
    """Deleting removes the content for good (pages, versions, documents, their stored originals and passages);
    the knowledge base row stays, marked deleted, so the audit log still names it."""
    from .files import delete_files_where
    from ..models import FileRecord

    kb = load_kb(db, user_id, kb_id, "build.knowledge.review")
    file_ids = [d.file_id for d in db.scalars(select(KnowledgeDocumentRecord).where(KnowledgeDocumentRecord.kb_id == kb.id))]
    db.query(KnowledgeChunkRecord).filter(KnowledgeChunkRecord.kb_id == kb.id).delete()
    db.query(KnowledgeDocumentRecord).filter(KnowledgeDocumentRecord.kb_id == kb.id).delete()
    page_ids = select(KnowledgePageRecord.id).where(KnowledgePageRecord.kb_id == kb.id)
    db.query(KnowledgePageVersionRecord).filter(KnowledgePageVersionRecord.page_id.in_(page_ids)).delete(
        synchronize_session=False)
    db.query(KnowledgePageRecord).filter(KnowledgePageRecord.kb_id == kb.id).delete()
    if file_ids:
        delete_files_where(db, FileRecord.id.in_(file_ids))
    kb.deleted_at = now_utc()
    db.commit()
    return kb


# ------------------------------------------------------------------ pages

def page_to_dict(page: KnowledgePageRecord, *, full: bool = True) -> dict[str, Any]:
    data = {"id": page.id, "kb_id": page.kb_id, "slug": page.slug, "type": page.type, "title": page.title,
            "status": page.status, "version": page.version, "approved_version": page.approved_version,
            "approved_at": page.approved_at, "updated_at": page.updated_at}
    if full:
        data.update(body=page.body, meta=page.meta or {}, approved_title=page.approved_title,
                    approved_body=page.approved_body)
    return data


def _clean_meta(meta: Any) -> dict[str, Any] | None:
    """Frontmatter fields as plain JSON (dates become text); None when not given, so a save keeps what is there."""
    if meta is None:
        return None
    if not isinstance(meta, dict):
        raise ServiceError("Page details (meta) must be a set of fields.", 422)
    try:
        text = json.dumps(meta, default=str, ensure_ascii=False)
    except (TypeError, ValueError, RecursionError) as error:
        raise ServiceError("Page details (meta) could not be read.", 422) from error
    if len(text) > MAX_META:
        raise ServiceError(f"Keep page details (meta) under {MAX_META:,} characters.", 422)
    return json.loads(text)


def _clean_page(data: dict[str, Any]) -> tuple[str, str, str, dict[str, Any] | None]:
    title = str(data.get("title") or "").strip()[:200]
    page_type = str(data.get("type") or "").strip()
    body = str(data.get("body") or "")
    meta = _clean_meta(data.get("meta"))
    if not title:
        raise ServiceError("Give the page a title.", 422)
    if not TYPE_RE.match(page_type):
        raise ServiceError("Give the page a type, such as policy, procedure or form (letters, numbers, spaces).", 422)
    if len(body) > MAX_BODY:
        raise ServiceError(f"Keep a page under {MAX_BODY:,} characters; split longer ones.", 422)
    return title, page_type, body, meta


def _snapshot(db: Session, page: KnowledgePageRecord, user_id: int | None) -> None:
    db.add(KnowledgePageVersionRecord(page_id=page.id, version=page.version, title=page.title, type=page.type,
                                      body=page.body, meta=page.meta or {}, created_by=user_id))


def _unique_slug(db: Session, kb_id: int, wanted: str) -> str:
    slug, n = wanted, 1
    while db.scalar(select(KnowledgePageRecord.id).where(KnowledgePageRecord.kb_id == kb_id,
                                                         KnowledgePageRecord.slug == slug)):
        n += 1
        slug = f"{wanted[:110]}-{n}"
    return slug


def list_pages(db: Session, user_id: int | None, kb_id: int) -> list[dict[str, Any]]:
    kb = load_kb(db, user_id, kb_id)
    rows = db.scalars(select(KnowledgePageRecord).where(KnowledgePageRecord.kb_id == kb.id)
                      .order_by(KnowledgePageRecord.title))
    return [page_to_dict(p, full=False) for p in rows]


def create_page(db: Session, user_id: int | None, kb_id: int, data: dict[str, Any]) -> KnowledgePageRecord:
    kb = load_kb(db, user_id, kb_id, "build.knowledge.edit")
    title, page_type, body, meta = _clean_page(data)
    page = KnowledgePageRecord(kb_id=kb.id, slug=_unique_slug(db, kb.id, slugify(str(data.get("slug") or title))),
                               type=page_type, title=title, body=body, meta=meta or {}, status="draft", version=1,
                               updated_by=user_id)
    db.add(page)
    db.flush()
    _snapshot(db, page, user_id)
    kb.updated_at = now_utc()
    db.commit()
    db.refresh(page)
    return page


def _load_page(db: Session, user_id: int | None, kb_id: int, page_id: int, key: str):
    kb = load_kb(db, user_id, kb_id, key)
    page = db.get(KnowledgePageRecord, page_id)
    if page is None or page.kb_id != kb.id:
        raise NotFound("Page not found.")
    return kb, page


def get_page(db: Session, user_id: int | None, kb_id: int, page_id: int) -> KnowledgePageRecord:
    return _load_page(db, user_id, kb_id, page_id, "build.knowledge.view")[1]


def update_page(db: Session, user_id: int | None, kb_id: int, page_id: int, data: dict[str, Any]) -> KnowledgePageRecord:
    kb, page = _load_page(db, user_id, kb_id, page_id, "build.knowledge.edit")
    title, page_type, body, meta = _clean_page(data)
    page.title, page.type, page.body = title, page_type, body
    if meta is not None:
        page.meta = meta
    page.version += 1
    page.status = "draft"
    page.updated_by = user_id
    _snapshot(db, page, user_id)
    kb.updated_at = now_utc()
    db.commit()
    db.refresh(page)
    return page


def approve_page(db: Session, user_id: int | None, kb_id: int, page_id: int, version: Any = None) -> KnowledgePageRecord:
    """Approves the version the reviewer read: if someone saved since, nothing changes and they see the new one."""
    _, page = _load_page(db, user_id, kb_id, page_id, "build.knowledge.review")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ServiceError("Say which version you are approving (version).", 422)
    if version != page.version:
        raise ServiceError(f"This page changed while you were reading: it is now version {page.version}. "
                           "Read it again before approving.", 409)
    page.approved_version, page.approved_title, page.approved_type = page.version, page.title, page.type
    page.approved_body, page.approved_meta = page.body, dict(page.meta or {})
    page.approved_by, page.approved_at, page.status = user_id, now_utc(), "approved"
    row = db.scalar(select(KnowledgePageVersionRecord).where(KnowledgePageVersionRecord.page_id == page.id,
                                                             KnowledgePageVersionRecord.version == page.version))
    if row is not None:
        from . import embeddings
        try:
            row.embedding = embeddings.embed([_page_text(row.title, row.type, row.body)])[0]
        except Exception:  # approval must not depend on the model; the first search fills it in
            log.warning("knowledge: page %s approved without a meaning vector (embedder unavailable)", page.id)
    db.commit()
    db.refresh(page)
    return page


def delete_page(db: Session, user_id: int | None, kb_id: int, page_id: int) -> KnowledgePageRecord:
    """Retiring a page is a review decision: agents stop using it at once. Its versions go with it."""
    kb, page = _load_page(db, user_id, kb_id, page_id, "build.knowledge.review")
    db.query(KnowledgePageVersionRecord).filter(KnowledgePageVersionRecord.page_id == page.id).delete()
    db.delete(page)
    kb.updated_at = now_utc()
    db.commit()
    return page


def page_versions(db: Session, user_id: int | None, kb_id: int, page_id: int) -> list[dict[str, Any]]:
    _, page = _load_page(db, user_id, kb_id, page_id, "build.knowledge.view")
    rows = db.execute(select(KnowledgePageVersionRecord, UserRecord)
                      .outerjoin(UserRecord, UserRecord.id == KnowledgePageVersionRecord.created_by)
                      .where(KnowledgePageVersionRecord.page_id == page.id)
                      .order_by(KnowledgePageVersionRecord.version.desc())).all()
    return [{"version": v.version, "title": v.title, "type": v.type, "body": v.body, "created_at": v.created_at,
             "by": (u.name or u.email) if u else None, "approved": v.version == page.approved_version} for v, u in rows]


def _page_text(title: str, type_: str, body: str) -> str:
    return f"{title}\n{type_}\n{body or ''}"


def _approved_vectors(db: Session, kb: KnowledgeBaseRecord) -> dict[int, list[float]]:
    """The meaning vector of each approved page's approved version; pages approved before slice 2 get theirs now."""
    from . import embeddings

    rows = db.scalars(select(KnowledgePageVersionRecord)
                      .join(KnowledgePageRecord, KnowledgePageRecord.id == KnowledgePageVersionRecord.page_id)
                      .where(KnowledgePageRecord.kb_id == kb.id,
                             KnowledgePageVersionRecord.version == KnowledgePageRecord.approved_version)).all()
    missing = [r for r in rows if not r.embedding]
    if missing:
        try:
            vectors = embeddings.embed([_page_text(r.title, r.type, r.body) for r in missing])
            for r, v in zip(missing, vectors):
                r.embedding = v
            db.commit()
        except Exception:  # embedder down, or a page deleted meanwhile: rank these by words this time
            db.rollback()
            log.warning("knowledge: could not store page vectors for knowledge base %s", kb.id)
    return {r.page_id: r.embedding for r in rows if r.embedding}


def agent_pages(db: Session, kb: KnowledgeBaseRecord) -> list[dict[str, Any]]:
    """What agents may read: the approved copy of each approved page."""
    rows = db.scalars(select(KnowledgePageRecord).where(KnowledgePageRecord.kb_id == kb.id,
                                                        KnowledgePageRecord.approved_version.is_not(None))
                      .order_by(KnowledgePageRecord.id))
    return [{"page_id": p.id, "slug": p.slug, "title": p.approved_title, "type": p.approved_type,
             "version": p.approved_version, "text": p.approved_body or "", "meta": p.approved_meta or {}} for p in rows]


# ------------------------------------------------------------------ OKF bundles

def _frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        raise ValueError("The file has no frontmatter (it must start with a --- block).")
    parts = text.split("\n---", 1)
    if len(parts) != 2:
        raise ValueError("The frontmatter block is not closed with ---.")
    try:
        meta = yaml.safe_load(parts[0][3:]) or {}
    except yaml.YAMLError as error:
        raise ValueError(f"The frontmatter is not valid YAML: {str(error).splitlines()[0]}") from error
    if not isinstance(meta, dict):
        raise ValueError("The frontmatter must be a set of fields.")
    return meta, parts[1].lstrip("\n")


def export_okf(db: Session, user_id: int | None, kb_id: int) -> bytes:
    kb = load_kb(db, user_id, kb_id)
    pages = agent_pages(db, kb)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        index = [f"---\ntype: index\ntitle: {yaml.safe_dump(kb.name).strip()}\n---\n", f"# {kb.name}\n"]
        for p in pages:
            meta = {"type": p["type"], "title": p["title"], "version": p["version"],
                    **{k: v for k, v in (p["meta"] or {}).items() if k not in ("type", "title", "version")}}
            z.writestr(f"pages/{p['slug']}.md",
                       "---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True) + "---\n" + p["text"])
            index.append(f"- [{p['title']}](pages/{p['slug']}.md) ({p['type']})")
        z.writestr("index.md", "\n".join(index) + "\n")
    return buf.getvalue()


def import_okf(db: Session, user_id: int | None, kb_id: int, data: bytes) -> dict[str, Any]:
    kb = load_kb(db, user_id, kb_id, "build.knowledge.edit")
    try:
        bundle = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise ServiceError("That is not a zip file. Export an OKF bundle as a .zip and upload it.", 422) from error
    names = [n for n in bundle.namelist() if n.lower().endswith(".md") and not n.endswith("/")
             and n.rsplit("/", 1)[-1].lower() not in ("index.md", "log.md", "readme.md")]
    if len(names) > MAX_IMPORT_FILES:
        raise ServiceError(f"A bundle can hold up to {MAX_IMPORT_FILES} pages.", 422)
    sizes = {info.filename: info.file_size for info in bundle.infolist()}
    if sum(sizes[n] for n in names) > MAX_IMPORT_TOTAL:
        raise ServiceError("The bundle is too large once unpacked (over 50 MB of pages).", 422)
    too_big = [n for n in names if sizes[n] > MAX_IMPORT_MEMBER]
    if too_big:
        raise ServiceError(f"{too_big[0]} is too large once unpacked (over 2 MB); split it into smaller pages.", 422)
    created = updated = unchanged = 0
    problems: list[dict[str, str]] = []
    seen: dict[str, str] = {}
    for name in sorted(names):
        slug = slugify(name.rsplit("/", 1)[-1][:-3])
        if slug in seen:
            problems.append({"file": name, "reason": f"Same page name as {seen[slug]} ('{slug}'); skipped."})
            continue
        try:
            meta, body = _frontmatter(bundle.read(name).decode("utf-8-sig"))
            if not meta.get("type"):
                raise ValueError("The frontmatter has no type (the one field OKF requires).")
            body = body.replace("\r\n", "\n")
            heading = re.search(r"^#\s+(.+?)\s*$", body, re.M)
            fields = {"type": str(meta["type"]), "body": body,
                      "title": str(meta.get("title") or (heading.group(1) if heading else slug.replace("-", " "))),
                      "meta": {k: v for k, v in meta.items() if k not in ("type", "title", "version")}}
            title, page_type, clean_body, meta = _clean_page(fields)
        except (ValueError, UnicodeDecodeError, ServiceError) as error:
            problems.append({"file": name, "reason": getattr(error, "message", None) or str(error)})
            continue
        seen[slug] = name
        existing = db.scalar(select(KnowledgePageRecord).where(KnowledgePageRecord.kb_id == kb.id,
                                                               KnowledgePageRecord.slug == slug))
        if existing is None:
            create_page(db, user_id, kb.id, {**fields, "slug": slug})
            created += 1
        elif (existing.title, existing.type, existing.body, dict(existing.meta or {})) == \
                (title, page_type, clean_body, dict(meta or {})):
            unchanged += 1  # same content: no new version, so an approval stays put
        else:
            update_page(db, user_id, kb.id, existing.id, fields)
            updated += 1
    return {"created": created, "updated": updated, "unchanged": unchanged, "problems": problems}


# ------------------------------------------------------------------ documents (RAG)

MAX_DOCUMENT = 20 * 1024 * 1024
MIN_PASSAGE_SCORE = 0.05
# A page with no shared words must be at least this close in meaning. The local model scores unrelated English
# text higher than the hash embedder does, so its bar is higher (to be calibrated on real pages).
MIN_PAGE_MEANING = {"hash": 0.30, "local": 0.55}
STOP_WORDS = frozenset("the and for are but not you all any can her his its our out was who how what when where why "
                       "which with this that these those from have has had does did will would should could into "
                       "about there their them they then than your yours also just only very".split())
log = logging.getLogger(__name__)


def min_page_meaning() -> float:
    from ..config import get_settings
    return MIN_PAGE_MEANING.get(get_settings().knowledge_embeddings, MIN_PAGE_MEANING["local"])
PAGE_WORD_WEIGHT = 0.15  # each word hit (title hits count twice) adds this to the cosine
WORD = re.compile(r"[a-z0-9]+")


def document_to_dict(doc: KnowledgeDocumentRecord) -> dict[str, Any]:
    return {"id": doc.id, "kb_id": doc.kb_id, "name": doc.name, "status": doc.status, "pages": doc.pages,
            "chunks": doc.chunks, "warnings": doc.warnings or [], "error": doc.error, "file_id": doc.file_id,
            "approved_at": doc.approved_at, "approved_by": doc.approved_by, "created_at": doc.created_at}


def list_documents(db: Session, user_id: int | None, kb_id: int) -> list[dict[str, Any]]:
    kb = load_kb(db, user_id, kb_id)
    rows = db.scalars(select(KnowledgeDocumentRecord).where(KnowledgeDocumentRecord.kb_id == kb.id)
                      .order_by(KnowledgeDocumentRecord.created_at.desc(), KnowledgeDocumentRecord.id.desc()))
    return [document_to_dict(d) for d in rows]


def add_document(db: Session, user_id: int | None, kb_id: int, *, name: str, mime: str,
                 data: bytes) -> KnowledgeDocumentRecord:
    """Store the original (so citations can link to it) and queue it for indexing."""
    from .files import upload_file

    kb = load_kb(db, user_id, kb_id, "build.knowledge.edit")
    if len(data) > MAX_DOCUMENT:
        raise ServiceError("Keep a document under 20 MB; split larger ones.", 413)
    if not data:
        raise ServiceError("The file is empty.", 422)
    stored = upload_file(db, user_id, data=data, name=name, mime=mime, workspace_id=kb.workspace_id,
                         check_access=False)
    doc = KnowledgeDocumentRecord(kb_id=kb.id, file_id=stored.id, name=stored.name, status="queued", warnings=[],
                                  created_by=user_id)
    db.add(doc)
    kb.updated_at = now_utc()
    db.commit()
    db.refresh(doc)
    return doc


def fail_interrupted_documents(db: Session, older_than_minutes: int = 15) -> int:
    """At start-up: reading runs inside the API process, so a document still queued long after its upload was
    cut off by a restart. (The age check spares a document another API process is reading right now.)"""
    from datetime import timedelta

    cutoff = now_utc() - timedelta(minutes=older_than_minutes)
    rows = list(db.scalars(select(KnowledgeDocumentRecord).where(KnowledgeDocumentRecord.status == "queued",
                                                                 KnowledgeDocumentRecord.created_at <= cutoff)))
    for doc in rows:
        doc.status, doc.error = "failed", "Reading was interrupted by a restart. Delete it and upload it again."
    db.commit()
    return len(rows)


def index_document(db: Session, document_id: int) -> None:
    """Read, split and embed one document (runs after the upload answers). Failures are recorded on the document."""
    from . import embeddings
    from .files import read_file_bytes
    from ..models import FileRecord
    from .knowledge_text import chunk, extract_pages

    doc = db.get(KnowledgeDocumentRecord, document_id)
    if doc is None or doc.status != "queued":
        return
    try:
        record = db.get(FileRecord, doc.file_id)
        pages, warnings = extract_pages(read_file_bytes(record), record.name, record.mime)
        pieces = chunk(pages)
        if not pieces:
            raise ValueError("No readable text was found" + (f" ({'; '.join(warnings)})" if warnings else "."))
        vectors = []
        for start in range(0, len(pieces), 64):
            vectors += embeddings.embed([p[2] for p in pieces[start:start + 64]])
        db.query(KnowledgeChunkRecord).filter(KnowledgeChunkRecord.document_id == doc.id).delete()
        db.add_all(KnowledgeChunkRecord(kb_id=doc.kb_id, document_id=doc.id, page_no=page_no, ordinal=ordinal,
                                        text=text, embedding=vector)
                   for (page_no, ordinal, text), vector in zip(pieces, vectors))
        doc.status, doc.pages, doc.chunks, doc.warnings, doc.error = "ready", len(pages) + len(warnings), len(pieces), \
            warnings, None
    except Exception as error:  # noqa: BLE001 - any failure is shown on the document, never lost
        db.rollback()
        doc = db.get(KnowledgeDocumentRecord, document_id)
        if doc is None:  # deleted while it was being read
            return
        doc.status, doc.error = "failed", (str(error) or type(error).__name__)[:500]
    db.commit()


def approve_document(db: Session, user_id: int | None, kb_id: int, document_id: int) -> KnowledgeDocumentRecord:
    """A reviewer checks what was read (the passages, any warnings) before agents may quote it."""
    _, doc = _load_document(db, user_id, kb_id, document_id, "build.knowledge.review")
    if doc.status != "ready":
        raise ServiceError("Only a document that has been read can be approved. Wait for it, or upload it again.", 409)
    doc.approved_at, doc.approved_by = now_utc(), user_id
    db.commit()
    db.refresh(doc)
    return doc


def _load_document(db: Session, user_id: int | None, kb_id: int, document_id: int, key: str):
    kb = load_kb(db, user_id, kb_id, key)
    doc = db.get(KnowledgeDocumentRecord, document_id)
    if doc is None or doc.kb_id != kb.id:
        raise NotFound("Document not found.")
    return kb, doc


def delete_document(db: Session, user_id: int | None, kb_id: int, document_id: int) -> KnowledgeDocumentRecord:
    _, doc = _load_document(db, user_id, kb_id, document_id, "build.knowledge.edit")
    from .files import delete_files_where
    from ..models import FileRecord

    db.query(KnowledgeChunkRecord).filter(KnowledgeChunkRecord.document_id == doc.id).delete()
    delete_files_where(db, FileRecord.id == doc.file_id)  # the original goes too: it may hold patient data
    db.delete(doc)
    db.commit()
    return doc


# ------------------------------------------------------------------ search

def _words(text: str) -> set[str]:
    return {w for w in WORD.findall(text.lower()) if len(w) > 2 and w not in STOP_WORDS}


def search(db: Session, kb: KnowledgeBaseRecord, query: str, limit: int = 8) -> dict[str, Any]:
    """Approved pages first (matched on title, type and text), then passages of approved documents by meaning."""
    from . import embeddings

    query = (query or "").strip()
    if not query:
        raise ServiceError("Ask a question first.", 422)
    if isinstance(limit, bool):
        limit = None
    try:
        limit = max(1, min(int(limit if limit is not None else 8), 20))
    except (TypeError, ValueError, OverflowError):
        raise ServiceError("The limit must be a whole number (1 to 20).", 422) from None
    wanted = _words(query)
    question: list[float] | None = None
    scored = []
    pages_now = agent_pages(db, kb)
    vectors: dict[int, list[float]] = {}
    if pages_now:
        try:
            question = embeddings.embed([query])[0]
            vectors = _approved_vectors(db, kb)
        except Exception:
            log.warning("knowledge: embedder unavailable; pages ranked by words only")
    threshold = min_page_meaning()
    for page in pages_now:
        hits = 2 * len(wanted & _words(page["title"] + " " + page["type"])) + len(wanted & _words(page["text"]))
        vector = vectors.get(page["page_id"])
        meaning = embeddings.cosine(question, vector) if vector and question else 0.0
        if hits or meaning >= threshold:
            scored.append((meaning + PAGE_WORD_WEIGHT * hits, page))
    scored.sort(key=lambda item: -item[0])
    pages = [{"page_id": p["page_id"], "title": p["title"], "type": p["type"], "version": p["version"],
              "slug": p["slug"], "text": p["text"][:4000]} for _, p in scored[:3]]
    passages: list[dict[str, Any]] = []
    rows = db.execute(select(KnowledgeChunkRecord, KnowledgeDocumentRecord.name)
                      .join(KnowledgeDocumentRecord, KnowledgeDocumentRecord.id == KnowledgeChunkRecord.document_id)
                      .where(KnowledgeChunkRecord.kb_id == kb.id, KnowledgeDocumentRecord.status == "ready",
                             KnowledgeDocumentRecord.approved_at.is_not(None))).all()
    if rows:
        try:
            question = question or embeddings.embed([query])[0]
        except Exception as error:
            raise ServiceError("Searching documents is not available right now; try again shortly.", 503) from error
        ranked = sorted(((embeddings.cosine(question, c.embedding), c, name) for c, name in rows),
                        key=lambda item: -item[0])
        passages = [{"document_id": c.document_id, "document": name, "page": c.page_no, "text": c.text,
                     "score": round(score, 4)} for score, c, name in ranked[:limit] if score >= MIN_PASSAGE_SCORE]
    return {"pages": pages, "passages": passages}


def search_for_person(db: Session, user_id: int | None, kb_id: int, query: str, limit: int = 8) -> dict[str, Any]:
    return search(db, load_kb(db, user_id, kb_id), query, limit)


def load_kb_for_run(db: Session, kb_id: int, workflow_id: str | None) -> KnowledgeBaseRecord:
    from .common import Forbidden
    from .files import resolve_run_context

    kb = db.get(KnowledgeBaseRecord, kb_id)
    if kb is None or kb.deleted_at is not None:
        raise NotFound("Knowledge base not found.")
    workspace_id, _, _ = resolve_run_context(db, workflow_id or "")
    if workspace_id is None:
        raise Forbidden("The run is unknown, so it can't read knowledge.")
    if workspace_id != kb.workspace_id:
        raise Forbidden("This knowledge base belongs to another workspace.")
    return kb
