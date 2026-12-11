"""Knowledge bases (PRD B-11). See services/knowledge.py."""
from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..deps import current_user_id, get_db, require_internal_token
from ..rate_limiter import rate_limit
from ..services import knowledge as svc
from ..services.audit import audit

router = APIRouter(tags=["knowledge"])
MAX_BUNDLE = 20 * 1024 * 1024


def _audit(request: Request, db: Session, action: str, kb, **details) -> None:
    audit(request, db, action, resource_type="knowledge_base", resource_id=kb.id, workspace_id=kb.workspace_id,
          details=details)


@router.get("/workspaces/{workspace_id}/knowledge")
def list_kbs(workspace_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.list_kbs(db, user_id, workspace_id)


@router.post("/workspaces/{workspace_id}/knowledge", status_code=status.HTTP_201_CREATED)
def create_kb(workspace_id: int, request: Request, payload: dict = Body(...),
              user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    kb = svc.create_kb(db, user_id, workspace_id, payload)
    _audit(request, db, "knowledge.create", kb, name=kb.name, sensitive=kb.sensitive)
    return svc.kb_to_dict(db, kb)


@router.get("/knowledge/{kb_id}")
def get_kb(kb_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.kb_to_dict(db, svc.load_kb(db, user_id, kb_id))


@router.patch("/knowledge/{kb_id}")
def update_kb(kb_id: int, request: Request, payload: dict = Body(...),
              user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    kb = svc.update_kb(db, user_id, kb_id, payload)
    _audit(request, db, "knowledge.update", kb, fields=sorted(payload))
    return svc.kb_to_dict(db, kb)


@router.delete("/knowledge/{kb_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_kb(kb_id: int, request: Request, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    kb = svc.delete_kb(db, user_id, kb_id)
    _audit(request, db, "knowledge.delete", kb, name=kb.name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/knowledge/{kb_id}/pages")
def list_pages(kb_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.list_pages(db, user_id, kb_id)


@router.post("/knowledge/{kb_id}/pages", status_code=status.HTTP_201_CREATED)
def create_page(kb_id: int, request: Request, payload: dict = Body(...),
                user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    page = svc.create_page(db, user_id, kb_id, payload)
    _audit(request, db, "knowledge.page_save", svc.load_kb(db, user_id, kb_id), page_id=page.id, version=page.version)
    return svc.page_to_dict(page)


@router.get("/knowledge/{kb_id}/pages/{page_id}")
def get_page(kb_id: int, page_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.page_to_dict(svc.get_page(db, user_id, kb_id, page_id))


@router.put("/knowledge/{kb_id}/pages/{page_id}")
def update_page(kb_id: int, page_id: int, request: Request, payload: dict = Body(...),
                user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    page = svc.update_page(db, user_id, kb_id, page_id, payload)
    _audit(request, db, "knowledge.page_save", svc.load_kb(db, user_id, kb_id), page_id=page.id, version=page.version)
    return svc.page_to_dict(page)


@router.post("/knowledge/{kb_id}/pages/{page_id}/approve")
def approve_page(kb_id: int, page_id: int, request: Request, payload: dict | None = Body(None),
                 user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    page = svc.approve_page(db, user_id, kb_id, page_id, (payload or {}).get("version"))
    _audit(request, db, "knowledge.page_approve", svc.load_kb(db, user_id, kb_id), page_id=page.id,
           version=page.approved_version)
    return svc.page_to_dict(page)


@router.delete("/knowledge/{kb_id}/pages/{page_id}", status_code=204)
def delete_page(kb_id: int, page_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                db: Session = Depends(get_db)):
    kb = svc.load_kb(db, user_id, kb_id)
    page = svc.delete_page(db, user_id, kb_id, page_id)
    _audit(request, db, "knowledge.page_delete", kb, page_id=page_id, title=page.title)
    return Response(status_code=204)


@router.post("/knowledge/{kb_id}/import-ontology")
def import_ontology(kb_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                    db: Session = Depends(get_db)):
    """The published ontology's object pages, as drafts a reviewer approves (people and agents read the same)."""
    from ..services import ontology

    kb = svc.load_kb(db, user_id, kb_id, "build.knowledge.edit")
    bundle = ontology.export_okf(db, user_id, kb.workspace_id)  # needs build.ontology.view
    result = svc.import_okf(db, user_id, kb_id, bundle)
    _audit(request, db, "knowledge.import_ontology", kb, created=result["created"], updated=result["updated"])
    return result


@router.get("/knowledge/{kb_id}/pages/{page_id}/versions")
def page_versions(kb_id: int, page_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.page_versions(db, user_id, kb_id, page_id)


@router.get("/knowledge/{kb_id}/export.okf.zip")
def export_okf(kb_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    data = svc.export_okf(db, user_id, kb_id)
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="knowledge-{kb_id}.okf.zip"'})


@router.post("/knowledge/{kb_id}/import")
async def import_okf(kb_id: int, request: Request, file: UploadFile = File(...),
                     user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    data = await file.read(MAX_BUNDLE + 1)
    if len(data) > MAX_BUNDLE:
        from ..services.common import ServiceError
        raise ServiceError("Keep a bundle under 20 MB.", 413)
    result = svc.import_okf(db, user_id, kb_id, data)
    _audit(request, db, "knowledge.import", svc.load_kb(db, user_id, kb_id), created=result["created"],
           updated=result["updated"], problems=len(result["problems"]))
    return result


# ------------------------------------------------------------------ documents and search

def _index(document_id: int) -> None:
    with SessionLocal() as db:
        svc.index_document(db, document_id)


@router.get("/knowledge/{kb_id}/documents")
def list_documents(kb_id: int, user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    return svc.list_documents(db, user_id, kb_id)


@router.post("/knowledge/{kb_id}/documents", status_code=status.HTTP_201_CREATED)
async def add_document(kb_id: int, request: Request, background: BackgroundTasks, file: UploadFile = File(...),
                       user_id: int | None = Depends(current_user_id), db: Session = Depends(get_db)):
    data = await file.read(svc.MAX_DOCUMENT + 1)
    doc = svc.add_document(db, user_id, kb_id, name=file.filename or "document", mime=file.content_type or "", data=data)
    _audit(request, db, "knowledge.document_add", svc.load_kb(db, user_id, kb_id), document_id=doc.id,
           bytes=len(data))
    background.add_task(_index, doc.id)
    return svc.document_to_dict(doc)


@router.post("/knowledge/{kb_id}/documents/{document_id}/approve")
def approve_document(kb_id: int, document_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                     db: Session = Depends(get_db)):
    doc = svc.approve_document(db, user_id, kb_id, document_id)
    _audit(request, db, "knowledge.document_approve", svc.load_kb(db, user_id, kb_id), document_id=doc.id)
    return svc.document_to_dict(doc)


@router.delete("/knowledge/{kb_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(kb_id: int, document_id: int, request: Request, user_id: int | None = Depends(current_user_id),
                    db: Session = Depends(get_db)):
    doc = svc.delete_document(db, user_id, kb_id, document_id)
    _audit(request, db, "knowledge.document_delete", svc.load_kb(db, user_id, kb_id), document_id=doc.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/knowledge/{kb_id}/search", dependencies=[Depends(rate_limit(max_requests=60, window_seconds=60))])
def search(kb_id: int, request: Request, payload: dict = Body(...), user_id: int | None = Depends(current_user_id),
           db: Session = Depends(get_db)):
    result = svc.search_for_person(db, user_id, kb_id, str(payload.get("query") or ""), payload.get("limit") or 8)
    _audit(request, db, "knowledge.search", svc.load_kb(db, user_id, kb_id), by="person",
           pages=[p["page_id"] for p in result["pages"]], passages=len(result["passages"]))
    return result


# ------------------------------------------------------------------ worker: the Knowledge block

internal_router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal_token)])


@internal_router.post("/knowledge/{kb_id}/search")
def search_for_run(kb_id: int, request: Request, payload: dict = Body(...), workflow_id: str = "",
                   db: Session = Depends(get_db)):
    """A run may only search knowledge bases of its own workspace (same rule as company databases)."""
    kb = svc.load_kb_for_run(db, kb_id, workflow_id)
    result = svc.search(db, kb, str(payload.get("query") or ""), payload.get("limit") or 8)
    _audit(request, db, "knowledge.search", kb, by="workflow", workflow_id=workflow_id[:200],
           pages=[p["page_id"] for p in result["pages"]], passages=len(result["passages"]))
    return result
