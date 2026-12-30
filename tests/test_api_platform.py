"""Testes de autenticação, contrato de erros e health check."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from app.config import get_settings
from app.errors import AppError
from app.infra.vector_repo import get_vector_repository
from app.services.llm import OllamaClient
from tests.conftest import _auth


def _payload():
    return {
        "session_id": "s1",
        "user_id": "USER01",
        "question": "Como cadastrar cliente?",
    }


def test_protected_routes_require_token(client):
    for request in (
        lambda: client.get("/contexts"),
        lambda: client.get("/docs/list"),
        lambda: client.post("/chat/ask", json=_payload()),
    ):
        response = request()
        assert response.status_code == 401
        assert response.json() == {"detail": "Não autorizado"}

    response = client.get("/docs/list", headers={"Authorization": "Bearer errado"})
    assert response.status_code == 401


def test_error_status_contract(client_with_fakes):
    assert (
        client_with_fakes.post(
            "/docs/upload", json={"title": "x"}, headers=_auth()
        ).status_code
        == 400
    )
    assert client_with_fakes.get("/contexts/inexistente", headers=_auth()).status_code == 404

    payload = {"slug": "erp", "name": "ERP", "system_prompt": "x"}
    assert (
        client_with_fakes.post("/contexts", json=payload, headers=_auth()).status_code
        == 409
    )
    assert (
        client_with_fakes.post(
            "/docs/upload",
            json={"title": "Vazio", "content": "   "},
            headers=_auth(),
        ).status_code
        == 422
    )


def test_upload_size_limit_returns_413(client_with_fakes, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    response = client_with_fakes.post(
        "/docs/upload-file",
        files={"file": ("a.txt", b"conteudo", "text/plain")},
        headers=_auth(),
    )
    assert response.status_code == 413


def test_health_has_no_internal_details(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.text
    for secret in ["ollama_host", "database_url", "test-token", "11434", "55432"]:
        assert secret not in body


def test_unexpected_errors_are_generic(db_session, app_with_broken_repo):
    from fastapi.testclient import TestClient

    with TestClient(app_with_broken_repo, raise_server_exceptions=False) as client:
        response = client.get("/docs/list", headers=_auth())
    assert response.status_code == 500
    assert response.json() == {"detail": "Erro interno do servidor"}
    assert "Traceback" not in response.text


@pytest.fixture
def app_with_broken_repo():
    from apiERP import app

    def broken_repo():
        raise RuntimeError("falha interna sensível")

    app.dependency_overrides[get_vector_repository] = broken_repo
    try:
        yield app
    finally:
        app.dependency_overrides.clear()


def test_ollama_timeout_and_upstream_error_are_mapped():
    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timeout")

    client = OllamaClient()
    client._client = httpx.AsyncClient(
        base_url=client.settings.ollama_host,
        transport=httpx.MockTransport(timeout_handler),
    )
    with pytest.raises(AppError) as timeout:
        asyncio.run(client.ask("prompt"))
    assert timeout.value.status_code == 504
    assert "11434" not in timeout.value.detail

    def error_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "interno"})

    client._client = httpx.AsyncClient(
        base_url=client.settings.ollama_host,
        transport=httpx.MockTransport(error_handler),
    )
    with pytest.raises(AppError) as upstream:
        asyncio.run(client.ask("prompt"))
    assert upstream.value.status_code == 502


def test_generation_budget_settings_defaults_and_overrides(monkeypatch):
    from pydantic import ValidationError

    from app.config import Settings

    base = {"_env_file": None, "api_token": "x", "database_url": "postgresql://localhost/db"}
    defaults = Settings(**base)
    assert (
        defaults.ollama_num_ctx,
        defaults.ollama_num_predict,
        defaults.ollama_think,
    ) == (8192, 2048, False)

    monkeypatch.setenv("OLLAMA_NUM_CTX", "24576")
    monkeypatch.setenv("OLLAMA_NUM_PREDICT", "3072")
    monkeypatch.setenv("OLLAMA_THINK", "true")
    custom = Settings(**base)
    assert (
        custom.ollama_num_ctx,
        custom.ollama_num_predict,
        custom.ollama_think,
    ) == (24576, 3072, True)

    with pytest.raises(ValidationError):
        Settings(**base, ollama_num_ctx=1024, ollama_num_predict=1024)

