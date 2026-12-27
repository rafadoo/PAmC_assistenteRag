"""Endpoints de chat com streaming e histórico por contexto."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.infra.db import get_db
from app.infra.vector_repo import VectorRepository, get_vector_repository
from app.schemas import AskRequest, AskResponse, HistoryResponse
from app.security import verify_token
from app.services.chat import ChatService
from app.services.llm import OllamaClient, get_llm_client

router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
    dependencies=[Depends(verify_token)],
)


def _service(
    db: Session = Depends(get_db),
    vectors: VectorRepository = Depends(get_vector_repository),
    llm: OllamaClient = Depends(get_llm_client),
) -> ChatService:
    return ChatService(db, vectors, llm)


@router.post("/ask", response_model=AskResponse)
async def ask_question(
    req: AskRequest,
    service: ChatService = Depends(_service),
) -> AskResponse:
    return await service.ask(req)


@router.post("/ask-stream")
async def ask_question_stream(
    req: AskRequest,
    service: ChatService = Depends(_service),
) -> StreamingResponse:
    return StreamingResponse(
        service.stream(req), media_type="text/markdown; charset=utf-8"
    )


@router.post("/ask-stream-sse")
async def ask_sse(
    req: AskRequest,
    service: ChatService = Depends(_service),
) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        async for token in service.stream(req):
            yield f"data: {json.dumps(token, ensure_ascii=False)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@router.get("/history/{session_id}", response_model=HistoryResponse)
def get_history(
    session_id: str,
    context_id: str | None = None,
    service: ChatService = Depends(_service),
) -> HistoryResponse:
    return service.history(session_id, context_id)
