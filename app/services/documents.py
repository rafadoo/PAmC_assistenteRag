"""Serviço de documentos e arquivos da base de conhecimento."""

from __future__ import annotations

import uuid
from collections import Counter
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import ARRAY, String, cast as sql_cast, func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.errors import AppError
from app.infra.file_store import delete_stored_file, save_upload
from app.infra.models import Context, Document
from app.infra.vector_repo import Chunk, SearchHit, VectorRepository
from app.schemas import CountResponse, DocListResponse, DocSummary, DocUpdate, SearchResult
from app.services.ingestion import ExtractedText, extract_text
from app.utils import normalize_tags


def make_chunks(
    extracted: ExtractedText,
    chunk_size: int,
    chunk_overlap: int,
) -> list[Chunk]:
    """Divide o texto em chunks com overlap e metadados de origem."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )
    chunks: list[Chunk] = []
    index = 0

    sources: list[tuple[str, int | None]] = []
    if extracted.pages:
        sources = [(page, number) for number, page in enumerate(extracted.pages, start=1)]
    else:
        sources = [(extracted.text, None)]

    for text, page in sources:
        for part in splitter.split_text(text):
            if not part.strip():
                continue
            metadata = {"source_page": page} if page is not None else {}
            chunks.append(Chunk(text=part, index=index, page=page, metadata=metadata))
            index += 1

    if not chunks:
        raise AppError(422, "Não foi possível extrair texto indexável")
    return chunks


class DocumentService:
    """Operações sobre documentos, sempre escopadas por contexto."""

    def __init__(
        self,
        db: Session,
        vectors: VectorRepository,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.vectors = vectors
        self.settings = settings or get_settings()

    def _get(self, doc_id: uuid.UUID, context: Context) -> Document:
        document = self.db.scalar(
            select(Document).where(
                Document.id == doc_id, Document.context_id == context.id
            )
        )
        if document is None:
            raise AppError(404, "Documento não encontrado")
        return document

    def _insert(
        self,
        context: Context,
        title: str,
        extracted: ExtractedText,
        tags: list[str],
        source_type: str,
        original_filename: str | None = None,
        storage_path: str | None = None,
    ) -> Document:
        document = Document(
            id=uuid.uuid4(),
            context_id=context.id,
            title=title,
            tags=tags,
            source_type=source_type,
            original_filename=original_filename,
            storage_path=storage_path,
            extracted_text=extracted.text,
        )
        self.db.add(document)
        self.db.flush()
        chunks = make_chunks(
            extracted, context.chunk_size, context.chunk_overlap
        )
        self.vectors.add_chunks(document, chunks)
        self.vectors.bump_corpus_version(context.id)
        self.db.commit()
        self.db.refresh(document)
        return document

    def create_text(
        self, context: Context, title: str, content: str, tags: list[str] | None
    ) -> Document:
        return self._insert(
            context,
            title,
            ExtractedText(text=content),
            normalize_tags(tags),
            "text",
        )

    def create_file(
        self,
        context: Context,
        title: str,
        filename: str | None,
        data: bytes,
        tags: list[str] | None = None,
    ) -> Document:
        storage_path, original_filename = save_upload(filename, data, self.settings)
        try:
            suffix = "." + original_filename.rsplit(".", 1)[-1].lower()
            extracted = extract_text(data, suffix)
            return self._insert(
                context,
                title,
                extracted,
                normalize_tags(tags),
                "file",
                original_filename=original_filename,
                storage_path=storage_path,
            )
        except Exception:
            self.db.rollback()
            delete_stored_file(storage_path, self.settings)
            raise

    def list(
        self,
        context: Context,
        page: int,
        page_size: int,
        tags: list[str] | None = None,
    ) -> DocListResponse:
        conditions = [Document.context_id == context.id]
        if tags:
            wanted = normalize_tags(tags)
            conditions.append(
                Document.tags.op("?|")(sql_cast(wanted, ARRAY(String)))
            )
        total = self.db.scalar(
            select(func.count()).select_from(Document).where(*conditions)
        ) or 0
        rows = self.db.scalars(
            select(Document)
            .where(*conditions)
            .order_by(Document.created_at.desc(), Document.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return DocListResponse(
            items=[self._summary(row, context.slug) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    def _summary(document: Document, context_slug: str) -> DocSummary:
        return DocSummary(
            doc_id=document.id,
            title=document.title,
            tags=document.tags,
            is_file=bool(document.storage_path),
            filename=document.original_filename,
            source_type=document.source_type,
            context_id=context_slug,
            created_at=document.created_at,
        )

    def search(
        self,
        context: Context,
        query: str,
        k: int,
        tags: list[str] | None = None,
    ) -> list[SearchResult]:
        hits: list[SearchHit] = self.vectors.search(
            context.id, query, k=k, tags=tags
        )
        return [
            SearchResult(
                doc_id=hit.doc_id,
                title=hit.title,
                score=round(hit.score, 6),
                chunk_index=hit.chunk_index,
                snippet=hit.snippet,
                context_id=context.slug,
            )
            for hit in hits
        ]

    def update(
        self, doc_id: uuid.UUID, context: Context, payload: DocUpdate
    ) -> Document:
        document = self._get(doc_id, context)
        if payload.title is not None:
            document.title = payload.title
        if payload.tags is not None:
            document.tags = normalize_tags(payload.tags)
        self.vectors.update_metadata(document)
        self.vectors.bump_corpus_version(context.id)
        self.db.commit()
        self.db.refresh(document)
        return document

    def delete(self, doc_id: uuid.UUID, context: Context) -> None:
        document = self.db.scalar(
            select(Document).where(
                Document.id == doc_id, Document.context_id == context.id
            )
        )
        if document is None:
            exists_elsewhere = self.db.scalar(
                select(Document.id).where(Document.id == doc_id)
            )
            if exists_elsewhere is None:
                return  # remoção idempotente
            raise AppError(404, "Documento não encontrado")
        storage_path = document.storage_path
        self.db.delete(document)
        self.vectors.bump_corpus_version(context.id)
        self.db.commit()
        delete_stored_file(storage_path, self.settings)

    def count(
        self, context: Context, tags: list[str] | None = None
    ) -> CountResponse:
        conditions = [Document.context_id == context.id]
        if tags:
            wanted = normalize_tags(tags)
            conditions.append(
                Document.tags.op("?|")(sql_cast(wanted, ARRAY(String)))
            )
        rows = self.db.scalars(
            select(Document.tags).where(*conditions)
        ).all()
        counter: Counter[str] = Counter()
        for row_tags in rows:
            counter.update(row_tags)
        return CountResponse(
            total_docs=len(rows),
            count_by_tag=dict(counter),
            context_id=context.slug,
        )
