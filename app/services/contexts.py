"""Serviço de contextos/assistentes e seed idempotente."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.errors import AppError
from app.infra.db import SessionLocal
from app.infra.models import Context
from app.schemas import ContextCreate, ContextUpdate

DEFAULT_CONTEXTS: tuple[dict[str, object], ...] = (
    {
        "slug": "erp",
        "name": "Assistente ERP",
        "system_prompt": "Você é um assistente do ERP.",
        "model": "llama3",
        "is_default": True,
    },
    {
        "slug": "specs-sdd",
        "name": "Assistente de Specs SDD",
        "system_prompt": (
            "Você é um assistente de engenharia de software especializado em "
            "Spec-Driven Development, OpenSpec e arquitetura de APIs."
        ),
        "model": "llama3",
    },
    {
        "slug": "estudos",
        "name": "Assistente de Estudos",
        "system_prompt": (
            "Você é um tutor de estudos que explica conceitos de forma didática "
            "e progressiva, com exemplos práticos."
        ),
        "model": "llama3",
    },
    {
        "slug": "suporte",
        "name": "Assistente de Suporte",
        "system_prompt": (
            "Você é um assistente de suporte técnico, objetivo e focado em "
            "resolver problemas em etapas verificáveis."
        ),
        "model": "llama3",
    },
    {
        "slug": "audio-reunioes",
        "name": "Assistente de Áudio e Reuniões",
        "system_prompt": (
            "Você é um assistente de reuniões que resume transcrições, destaca "
            "decisões, pendências e responsáveis."
        ),
        "model": "llama3",
    },
)


def _validate_chunking(chunk_size: int, chunk_overlap: int) -> None:
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise AppError(400, "chunk_overlap deve ser menor que chunk_size")


class ContextService:
    """Operações de domínio sobre assistentes/contextos."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    def resolve(self, context_id: str | None) -> Context:
        """Resolve o contexto da requisição, com fallback para o padrão."""
        slug = (context_id or self.settings.default_context_id).strip()
        context = self.db.scalar(
            select(Context).where(Context.slug == slug, Context.is_active.is_(True))
        )
        if context is None:
            raise AppError(404, "Contexto não encontrado")
        return context

    def list(self) -> list[Context]:
        return list(
            self.db.scalars(
                select(Context).where(Context.is_active.is_(True)).order_by(Context.slug)
            )
        )

    def get(self, slug: str) -> Context:
        context = self.db.scalar(select(Context).where(Context.slug == slug))
        if context is None or not context.is_active:
            raise AppError(404, "Contexto não encontrado")
        return context

    def create(self, payload: ContextCreate) -> Context:
        _validate_chunking(payload.chunk_size, payload.chunk_overlap)
        context = Context(
            id=uuid.uuid4(),
            slug=payload.slug.strip(),
            name=payload.name.strip(),
            system_prompt=payload.system_prompt,
            model=payload.model or self.settings.ollama_model,
            is_active=payload.is_active,
            retrieval_k=payload.retrieval_k,
            chunk_size=payload.chunk_size,
            chunk_overlap=payload.chunk_overlap,
        )
        self.db.add(context)
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(409, "Slug de contexto já existente") from exc
        self.db.refresh(context)
        return context

    def update(self, slug: str, payload: ContextUpdate) -> Context:
        context = self.get(slug)
        values = payload.model_dump(exclude_unset=True)
        if "chunk_size" in values or "chunk_overlap" in values:
            _validate_chunking(
                values.get("chunk_size", context.chunk_size),
                values.get("chunk_overlap", context.chunk_overlap),
            )
        if context.is_default and values.get("is_active") is False:
            raise AppError(409, "O contexto padrão não pode ser desativado")
        for key, value in values.items():
            if value is not None:
                setattr(context, key, value)
        self.db.commit()
        self.db.refresh(context)
        return context

    def remove(self, slug: str) -> None:
        context = self.get(slug)
        if context.is_default:
            raise AppError(409, "O contexto padrão não pode ser removido")
        context.is_active = False
        self.db.commit()


def seed_contexts(
    session_factory: Callable[[], Session] | sessionmaker | None = None,
    settings: Settings | None = None,
) -> None:
    """Cria os contextos iniciais uma vez, preservando customizações."""
    settings = settings or get_settings()
    factory = session_factory or SessionLocal  # type: ignore[assignment]
    with factory() as db:
        for spec in DEFAULT_CONTEXTS:
            slug = str(spec["slug"])
            exists = db.scalar(select(Context).where(Context.slug == slug))
            if exists is not None:
                continue
            db.add(
                Context(
                    id=uuid.uuid4(),
                    slug=slug,
                    name=str(spec["name"]),
                    system_prompt=str(spec["system_prompt"]),
                    model=str(spec["model"]),
                    is_default=bool(spec.get("is_default", False)),
                    is_active=True,
                    retrieval_k=settings.default_k,
                    chunk_size=settings.chunk_size,
                    chunk_overlap=settings.chunk_overlap,
                )
            )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
