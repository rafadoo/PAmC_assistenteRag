"""Endpoints de status da aplicação."""

from __future__ import annotations

import time

from fastapi import APIRouter

from app.config import get_settings
from app.infra.db import database_is_available
from app.schemas import HealthResponse

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Retorna status sem expor hosts, credenciais ou strings de conexão."""
    settings = get_settings()
    db_online = database_is_available()
    return HealthResponse(
        status="ok" if db_online else "degraded",
        default_model=settings.ollama_model,
        default_context=settings.default_context_id,
        db_status="online" if db_online else "offline",
        time=time.strftime("%Y-%m-%d %H:%M:%S"),
    )
