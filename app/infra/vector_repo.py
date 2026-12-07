"""Repositório vetorial em PostgreSQL/pgvector."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from uuid import UUID, uuid4

from fastapi import Depends
from langchain_ollama import OllamaEmbeddings
from sqlalchemy import ARRAY, Select, String, cast as sql_cast, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.errors import AppError
from app.infra.db import get_db
from app.infra.models import Context, Document, DocumentChunk
from app.utils import normalize_tags

Embedder = Callable[[list[str]], list[list[float]]]


@dataclass(frozen=True)
class Chunk:
    """Trecho de texto pronto para indexação."""

    text: str
    index: int
    page: int | None = None
    metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SearchHit:
    """Resultado de similaridade com score e origem."""

    doc_id: UUID
    title: str
    score: float
    chunk_index: int
    snippet: str
    content: str
    context_id: UUID


@lru_cache(maxsize=1)
def _ollama_embeddings(base_url: str, model: str) -> OllamaEmbeddings:
    return OllamaEmbeddings(model=model, base_url=base_url)


def default_embedder(texts: list[str]) -> list[list[float]]:
    """Gera embeddings com validação explícita de dimensão."""
    if not texts:
        return []
    settings = get_settings()
    client = _ollama_embeddings(settings.ollama_host, settings.embedding_model)
    vectors = client.embed_documents(texts)
    for vector in vectors:
        if len(vector) != settings.embedding_dim:
            raise AppError(
                502,
                f"Dimensão de embedding inesperada: esperado {settings.embedding_dim}",
            )
    return vectors


class VectorRepository:
    """Escrita e consulta de chunks vetoriais com filtro obrigatório de contexto."""

    def __init__(
        self,
        db: Session,
        embedder: Embedder | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.embedder = embedder or default_embedder
        self.settings = settings or get_settings()

    def embed_one(self, text: str) -> list[float]:
        vectors = self.embedder([text])
        if not vectors or len(vectors[0]) != self.settings.embedding_dim:
            raise AppError(502, "Embedding inválido retornado pelo modelo")
        return vectors[0]

    def add_chunks(self, document: Document, chunks: Sequence[Chunk]) -> None:
        """Indexa todos os chunks de um documento em lote."""
        if not chunks:
            raise AppError(422, "Nenhum chunk válido para indexar")
        vectors = self.embedder([chunk.text for chunk in chunks])
        if any(len(vector) != self.settings.embedding_dim for vector in vectors):
            raise AppError(502, "Dimensão de embedding incompatível com o índice")

        for chunk, vector in zip(chunks, vectors):
            metadata = {
                **chunk.metadata,
                "title": document.title,
                "tags": document.tags,
                "source_type": document.source_type,
            }
            self.db.add(
                DocumentChunk(
                    id=uuid4(),
                    document_id=document.id,
                    context_id=document.context_id,
                    chunk_index=chunk.index,
                    content=chunk.text,
                    page=chunk.page,
                    metadata_=metadata,
                    embedding=vector,
                )
            )
        self.db.flush()

    def search(
        self,
        context_id: UUID,
        query: str,
        k: int = 3,
        tags: list[str] | None = None,
    ) -> list[SearchHit]:
        """Busca por similaridade cosseno, sempre restrita ao contexto."""
        query_vector = self.embed_one(query)
        distance = DocumentChunk.embedding.cosine_distance(query_vector)
        score = (1 - distance).label("score")
        stmt: Select = (
            select(DocumentChunk, Document.title, score)
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(DocumentChunk.context_id == context_id)
        )
        if tags:
            wanted = normalize_tags(tags)
            stmt = stmt.where(
                Document.tags.op("?|")(sql_cast(wanted, ARRAY(String)))
            )
        stmt = stmt.order_by(distance).limit(max(1, min(k, 50)))

        hits: list[SearchHit] = []
        for chunk, title, similarity in self.db.execute(stmt).all():
            hits.append(
                SearchHit(
                    doc_id=chunk.document_id,
                    title=title,
                    score=float(similarity),
                    chunk_index=chunk.chunk_index,
                    snippet=chunk.content[:400],
                    content=chunk.content,
                    context_id=chunk.context_id,
                )
            )
        return hits

    def update_metadata(self, document: Document) -> None:
        """Propaga título e tags alterados para os metadados dos chunks."""
        for chunk in document.chunks:
            metadata = dict(chunk.metadata_ or {})
            metadata["title"] = document.title
            metadata["tags"] = document.tags
            chunk.metadata_ = metadata
        self.db.flush()

    def bump_corpus_version(self, context_id: UUID) -> None:
        """Invalida o cache de respostas do contexto após mutação documental."""
        context = self.db.get(Context, context_id)
        if context is not None:
            context.corpus_version += 1
            self.db.flush()


def get_vector_repository(
    db: Session = Depends(get_db),
) -> VectorRepository:
    """Dependency injetável (permite substituir o embedder nos testes)."""
    return VectorRepository(db)
