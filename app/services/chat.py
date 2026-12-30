"""Serviço de chat com prompt por contexto, cache e histórico persistentes."""

from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncIterator

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.errors import AppError
from app.infra.models import ChatMessage, ChatSession, Context, ResponseCache
from app.infra.vector_repo import VectorRepository
from app.schemas import AskRequest, AskResponse, HistoryResponse, MessageResponse
from app.services.contexts import ContextService
from app.services.llm import PROMPT_VERSION, OllamaClient, build_prompt


class ChatService:
    """Orquestra RAG, modelo, cache e histórico por contexto."""

    def __init__(
        self,
        db: Session,
        vectors: VectorRepository,
        llm: OllamaClient,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.vectors = vectors
        self.llm = llm
        self.settings = settings or get_settings()

    @staticmethod
    def _normalize_question(question: str) -> str:
        return " ".join(question.strip().lower().split())

    def _cache_key(
        self, context: Context, session_id: str, question: str, model: str
    ) -> str:
        payload = json.dumps(
            [
                context.slug,
                session_id,
                self._normalize_question(question),
                model,
                context.corpus_version,
                PROMPT_VERSION,
            ],
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _prepare(
        self, req: AskRequest, use_cache: bool
    ) -> tuple[Context, str, str | None, str, str | None]:
        context = ContextService(self.db, self.settings).resolve(req.context_id)
        model = req.model or self.settings.ollama_model or context.model
        key = self._cache_key(context, req.session_id, req.question, model)
        cached = None
        if use_cache:
            cached_row = self.db.scalar(
                select(ResponseCache).where(ResponseCache.key_hash == key)
            )
            if cached_row is not None:
                cached = cached_row.answer
        if cached is not None:
            return context, model, None, key, cached

        hits = self.vectors.search(context.id, req.question, k=context.retrieval_k)
        prompt = build_prompt(context, req.question, hits, self.settings)
        return context, model, prompt, key, None

    def _save_cache(
        self, context: Context, key: str, req: AskRequest, model: str, answer: str
    ) -> None:
        if self.db.get(ResponseCache, key) is None:
            self.db.add(
                ResponseCache(
                    key_hash=key,
                    context_id=context.id,
                    session_id=req.session_id,
                    question=self._normalize_question(req.question),
                    model=model,
                    corpus_version=context.corpus_version,
                    answer=answer,
                )
            )
            self.db.commit()

    def _save_history(self, context: Context, req: AskRequest, answer: str) -> None:
        session = self.db.get(
            ChatSession, (req.session_id, context.id)
        )
        if session is None:
            session = ChatSession(
                session_id=req.session_id,
                context_id=context.id,
                user_id=req.user_id,
            )
            self.db.add(session)
            self.db.flush()
        self.db.add(
            ChatMessage(
                session_id=req.session_id,
                context_id=context.id,
                role="user",
                text=req.question,
            )
        )
        self.db.add(
            ChatMessage(
                session_id=req.session_id,
                context_id=context.id,
                role="assistant",
                text=answer,
            )
        )
        self.db.commit()

    async def ask(self, req: AskRequest) -> AskResponse:
        context, model, prompt, key, cached = await run_in_threadpool(
            self._prepare, req, True
        )
        if cached is not None:
            answer = cached
        else:
            if prompt is None:
                raise AppError(500, "Não foi possível montar o prompt")
            answer = await self.llm.ask(prompt, model)
            await run_in_threadpool(self._save_cache, context, key, req, model, answer)
        await run_in_threadpool(self._save_history, context, req, answer)
        return AskResponse(
            session_id=req.session_id, answer=answer, context_id=context.slug
        )

    async def stream(self, req: AskRequest) -> AsyncIterator[str]:
        try:
            context, model, prompt, _, _ = await run_in_threadpool(
                self._prepare, req, False
            )
            if prompt is None:
                raise AppError(500, "Não foi possível montar o prompt")
            collected: list[str] = []
            async for token in self.llm.stream(prompt, model):
                collected.append(token)
                yield token
            await run_in_threadpool(self._save_history, context, req, "".join(collected))
        finally:
            self.db.close()

    def history(self, session_id: str, context_id: str | None) -> HistoryResponse:
        context = ContextService(self.db, self.settings).resolve(context_id)
        messages = self.db.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.session_id == session_id,
                ChatMessage.context_id == context.id,
            )
            .order_by(ChatMessage.id)
        ).all()
        return HistoryResponse(
            session_id=session_id,
            context_id=context.slug,
            messages=[MessageResponse.model_validate(item) for item in messages],
        )
