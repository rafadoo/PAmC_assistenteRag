"""Testes do cliente HTTP com transporte simulado."""

from __future__ import annotations

import json

import httpx
import pytest

from frontend.api_client import (
    ApiClient,
    ApiError,
    get_api_base_url,
    get_api_timeout,
)


def _client(handler, token: str = "abc") -> ApiClient:
    client = ApiClient(base_url="http://api-test", token=token)
    client._client = httpx.Client(
        base_url="http://api-test", transport=httpx.MockTransport(handler)
    )
    return client


def test_default_base_url(monkeypatch):
    monkeypatch.delenv("API_BASE_URL", raising=False)
    assert get_api_base_url() == "http://127.0.0.1:8000"
    monkeypatch.setenv("API_BASE_URL", "http://example:9000/")
    assert get_api_base_url() == "http://example:9000"


def test_bearer_header_is_sent():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json=[{"slug": "erp"}])

    assert _client(handler).list_contexts() == [{"slug": "erp"}]
    assert seen["auth"] == "Bearer abc"


def test_errors_are_translated():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"detail": "Não autorizado"})

    with pytest.raises(ApiError) as unauthorized:
        _client(handler).list_contexts()
    assert unauthorized.value.status_code == 401
    assert "token" in unauthorized.value.detail.lower()

    def not_found(_: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "Documento não encontrado"})

    with pytest.raises(ApiError) as missing:
        _client(not_found).list_docs("erp")
    assert missing.value.status_code == 404

    def server_error(_: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    with pytest.raises(ApiError) as failed:
        _client(server_error).list_contexts()
    assert failed.value.status_code == 500
    assert "boom" not in failed.value.detail


def _sse_response(tokens: list[str]) -> httpx.Response:
    body = "".join(f"data: {json.dumps(t, ensure_ascii=False)}\n\n" for t in tokens)
    return httpx.Response(
        200, content=body.encode("utf-8"), headers={"content-type": "text/event-stream"}
    )


def test_sse_stream_preserves_spaces():
    handler = lambda _: _sse_response(["", "O", " tema", " do", " livro"])
    tokens = list(_client(handler).ask_stream({"question": "oi"}))
    assert "".join(tokens) == "O tema do livro"


def test_sse_markdown_multiline_preserves_quotes_and_accents():
    tokens = [
        "## Resumo\n\n",
        '- **Ponto "A"** com açento: çãõ\n',
        "```python\r\nprint('olá')\r\n```\n",
        "  espaços  ",
    ]
    received = list(_client(lambda _: _sse_response(tokens)).ask_stream({"question": "oi"}))
    assert received == tokens
    assert "".join(received) == "".join(tokens)


def test_sse_invalid_payload_raises_api_error():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"data: nao-e-json\n\n",
            headers={"content-type": "text/event-stream"},
        )

    with pytest.raises(ApiError) as exc:
        list(_client(handler).ask_stream({"question": "oi"}))
    assert exc.value.status_code == 502


def test_timeout_configuration(monkeypatch):
    monkeypatch.delenv("API_TIMEOUT_S", raising=False)
    assert get_api_timeout() == 960.0
    monkeypatch.setenv("API_TIMEOUT_S", "45")
    assert get_api_timeout() == 45.0
    monkeypatch.setenv("API_TIMEOUT_S", "invalido")
    assert get_api_timeout() == 960.0

    monkeypatch.setenv("API_TIMEOUT_S", "12")
    assert _client(lambda _: httpx.Response(200, json={})).timeout == 12.0


def test_health_endpoint():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(
            200,
            json={"status": "ok", "default_model": "llama3", "default_context": "erp"},
        )

    info = _client(handler).health()
    assert info["status"] == "ok"


def test_upload_file_sends_multipart_fields():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.content
        return httpx.Response(201, json={"doc_id": "doc-1"})

    result = _client(handler).upload_file(
        "a.txt", b"conteudo", "Titulo", ["cliente"], "erp"
    )
    assert result["doc_id"] == "doc-1"
    assert b"conteudo" in seen["body"]
    assert b"cliente" in seen["body"]


def test_download_parses_filename():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"arquivo",
            headers={"content-disposition": 'attachment; filename="clientes.txt"'},
        )

    content, filename = _client(handler).download("doc-1", "erp")
    assert content == b"arquivo"
    assert filename == "clientes.txt"
