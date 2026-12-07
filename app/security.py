"""Autenticação Bearer com token único global."""

from __future__ import annotations

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.errors import AppError

_bearer = HTTPBearer(auto_error=False)


def verify_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """Valida o token e retorna o valor autenticado."""
    settings = get_settings()
    if credentials is None or credentials.credentials != settings.api_token:
        raise AppError(401, "Não autorizado")
    return credentials.credentials
