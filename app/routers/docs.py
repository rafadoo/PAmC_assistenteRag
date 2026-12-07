"""Endpoints de gestão da base de conhecimento."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import AppError
from app.infra.db import get_db
from app.infra.file_store import resolve_stored_path
from app.infra.vector_repo import VectorRepository, get_vector_repository
from app.schemas import (
    CountResponse,
    DocUpload,
    DocListResponse,
    DocSummary,
    DocUpdate,
    MultiDocUpload,
    SearchResult,
)
from app.security import verify_token
from app.services.contexts import ContextService
from app.services.documents import DocumentService

router = APIRouter(
    prefix="/docs",
    tags=["Docs"],
    dependencies=[Depends(verify_token)],
)

_READ_CHUNK = 1024 * 1024


def _service(
    db: Session = Depends(get_db),
    vectors: VectorRepository = Depends(get_vector_repository),
) -> DocumentService:
    return DocumentService(db, vectors)


def _context(db: Session, context_id: str | None):
    return ContextService(db).resolve(context_id)


@router.post("/upload", response_model=DocSummary, status_code=201)
def upload_doc(
    payload: DocUpload,
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> DocSummary:
    """Compatibilidade: recebe um documento por requisição."""
    context = _context(db, payload.context_id)
    document = service.create_text(
        context, payload.title, payload.content, payload.tags
    )
    return DocSummary(
        doc_id=document.id,
        title=document.title,
        tags=document.tags,
        is_file=False,
        filename=None,
        source_type=document.source_type,
        context_id=context.slug,
        created_at=document.created_at,
    )


@router.post("/upload-multiple", status_code=201)
def upload_multiple(
    payload: MultiDocUpload,
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> dict:
    documents: list[DocSummary] = []
    for item in payload.documents:
        context = _context(db, item.context_id)
        document = service.create_text(
            context, item.title, item.content, item.tags
        )
        documents.append(
            DocSummary(
                doc_id=document.id,
                title=document.title,
                tags=document.tags,
                is_file=False,
                filename=None,
                source_type=document.source_type,
                context_id=context.slug,
                created_at=document.created_at,
            )
        )
    return {"status": "success", "total_docs": len(documents), "documents": documents}


@router.post("/upload-file", status_code=201)
async def upload_file(
    file: UploadFile = File(...),
    title: str = Form(default="Sem título"),
    tags: list[str] = Form(default=[]),
    context_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> dict:
    data = bytearray()
    while True:
        piece = await file.read(_READ_CHUNK)
        if not piece:
            break
        data.extend(piece)
        if len(data) > get_settings().max_upload_bytes:
            raise AppError(413, "Arquivo excede o tamanho máximo permitido")

    context = _context(db, context_id)
    document = await run_in_threadpool(
        service.create_file,
        context,
        title,
        file.filename,
        bytes(data),
        tags,
    )
    return {
        "status": "success",
        "doc_id": document.id,
        "filename": document.original_filename,
        "title": document.title,
        "context_id": context.slug,
    }


@router.get("/list", response_model=DocListResponse)
def list_docs(
    context_id: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    tags: list[str] | None = Query(default=None),
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> DocListResponse:
    return service.list(_context(db, context_id), page, page_size, tags)


@router.get("/search", response_model=list[SearchResult])
def search_docs(
    query: str,
    context_id: str | None = None,
    k: int = Query(default=3, ge=1, le=50),
    tags: list[str] | None = Query(default=None),
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> list[SearchResult]:
    return service.search(_context(db, context_id), query, k, tags)


@router.get("/count", response_model=CountResponse)
def count_docs(
    context_id: str | None = None,
    tags: list[str] | None = Query(default=None),
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> CountResponse:
    return service.count(_context(db, context_id), tags)


@router.put("/update/{doc_id}", response_model=DocSummary)
def update_doc(
    doc_id: UUID,
    payload: DocUpdate,
    context_id: str | None = None,
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> DocSummary:
    context = _context(db, context_id)
    return DocumentService._summary(service.update(doc_id, context, payload), context.slug)


@router.delete("/{doc_id}")
def delete_doc(
    doc_id: UUID,
    context_id: str | None = None,
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> Response:
    service.delete(doc_id, _context(db, context_id))
    return Response(status_code=204)


@router.delete("/file/{doc_id}")
def delete_file(
    doc_id: UUID,
    context_id: str | None = None,
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> Response:
    """Alias legado de `DELETE /docs/{doc_id}`."""
    service.delete(doc_id, _context(db, context_id))
    return Response(status_code=204)


@router.get("/download/{doc_id}")
def download_file(
    doc_id: UUID,
    context_id: str | None = None,
    db: Session = Depends(get_db),
    service: DocumentService = Depends(_service),
) -> FileResponse:
    context = _context(db, context_id)
    document = service._get(doc_id, context)
    if not document.storage_path:
        raise AppError(404, "Arquivo não encontrado")
    path = resolve_stored_path(document.storage_path)
    if not path.exists():
        raise AppError(404, "Arquivo não encontrado")
    return FileResponse(path, filename=document.original_filename or path.name)
