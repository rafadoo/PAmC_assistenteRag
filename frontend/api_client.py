"""Cliente HTTP único da aplicação Streamlit."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from typing import Any

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
# Acima do OLLAMA_TIMEOUT_S padrão (900 s) para não cortar respostas longas.
DEFAULT_API_TIMEOUT_S = 960.0


def get_api_base_url() -> str:
    """Retorna a URL base configurada, com fallback para o endereço local."""
    configured = os.getenv("API_BASE_URL", DEFAULT_BASE_URL).strip()
    return configured.rstrip("/") or DEFAULT_BASE_URL


def get_api_timeout() -> float:
    """Retorna o timeout configurado, com padrão de 960 segundos."""
    try:
        return float(os.getenv("API_TIMEOUT_S", str(DEFAULT_API_TIMEOUT_S)))
    except (TypeError, ValueError):
        return DEFAULT_API_TIMEOUT_S


class ApiError(Exception):
    """Erro de comunicação com a API, já traduzido para o usuário."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ApiClient:
    """Expõe as operações da API com autenticação Bearer e erros consistentes."""

    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.base_url = (base_url or get_api_base_url()).rstrip("/")
        self.token = (token or "").strip()
        self.timeout = timeout if timeout is not None else get_api_timeout()
        self._client = httpx.Client(base_url=self.base_url, timeout=self.timeout)

    def _headers(self) -> dict[str, str]:
        if not self.token:
            return {}
        return {"Authorization": f"Bearer {self.token}"}

    @staticmethod
    def _detail(response: httpx.Response) -> str:
        try:
            payload = response.json()
            detail = payload.get("detail", "")
            if isinstance(detail, list):
                return "Requisição inválida"
            return str(detail) or f"Erro {response.status_code}"
        except (ValueError, AttributeError):
            return f"Erro {response.status_code}"

    def _handle(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        status = response.status_code
        detail = self._detail(response)
        if status == 401:
            raise ApiError(401, "Token inválido ou expirado. Informe o token novamente.")
        if status == 403:
            raise ApiError(403, "Acesso negado.")
        if status == 404:
            raise ApiError(404, f"Não encontrado: {detail}")
        if status == 409:
            raise ApiError(409, f"Conflito: {detail}")
        if status == 413:
            raise ApiError(413, "Arquivo acima do limite permitido.")
        if status == 422:
            raise ApiError(422, f"Conteúdo inválido: {detail}")
        raise ApiError(status, f"Falha na API ({status}): {detail}")

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._client.request(
                method, path, headers=self._headers(), **kwargs
            )
        except httpx.TimeoutException as exc:
            raise ApiError(504, "A API não respondeu no tempo limite.") from exc
        except httpx.HTTPError as exc:
            raise ApiError(502, "Não foi possível comunicar com a API.") from exc
        self._handle(response)
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    # --- contextos ---
    def list_contexts(self) -> list[dict]:
        return self._request("GET", "/contexts")

    def create_context(self, payload: dict) -> dict:
        return self._request("POST", "/contexts", json=payload)

    def update_context(self, slug: str, payload: dict) -> dict:
        return self._request("PUT", f"/contexts/{slug}", json=payload)

    def delete_context(self, slug: str) -> None:
        self._request("DELETE", f"/contexts/{slug}")

    # --- chat ---
    def ask(self, payload: dict) -> dict:
        return self._request("POST", "/chat/ask", json=payload)

    def ask_stream(self, payload: dict) -> Iterator[str]:
        """Decodifica tokens SSE em JSON string, preservando conteúdo integral."""
        try:
            with self._client.stream(
                "POST", "/chat/ask-stream-sse", json=payload, headers=self._headers()
            ) as response:
                self._handle(response)
                for line in response.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw:
                        continue
                    token = json.loads(raw)
                    if not isinstance(token, str):
                        raise ApiError(502, "Resposta de streaming inválida.")
                    if token:
                        yield token
        except (json.JSONDecodeError, ValueError) as exc:
            raise ApiError(502, "Resposta de streaming inválida.") from exc
        except httpx.TimeoutException as exc:
            raise ApiError(504, "A API não respondeu no tempo limite.") from exc
        except httpx.HTTPError as exc:
            raise ApiError(502, "Não foi possível comunicar com a API.") from exc

    def health(self) -> dict:
        """Consulta o health check público da API."""
        try:
            response = self._client.get("/health", timeout=5.0)
        except httpx.TimeoutException as exc:
            raise ApiError(504, "API indisponível.") from exc
        except httpx.HTTPError as exc:
            raise ApiError(502, "API indisponível.") from exc
        self._handle(response)
        return response.json()

    def history(self, session_id: str, context_id: str | None = None) -> dict:
        return self._request(
            "GET",
            f"/chat/history/{session_id}",
            params={"context_id": context_id} if context_id else None,
        )

    # --- documentos ---
    def upload_text(self, payload: dict) -> dict:
        return self._request("POST", "/docs/upload", json=payload)

    def upload_file(
        self,
        filename: str,
        data: bytes,
        title: str,
        tags: list[str],
        context_id: str,
    ) -> dict:
        return self._request(
            "POST",
            "/docs/upload-file",
            files={"file": (filename, data)},
            data={
                "title": title,
                "tags": tags,
                "context_id": context_id,
            },
        )

    def list_docs(
        self,
        context_id: str,
        page: int = 1,
        page_size: int = 10,
        tags: list[str] | None = None,
    ) -> dict:
        params: dict[str, Any] = {
            "context_id": context_id,
            "page": page,
            "page_size": page_size,
        }
        if tags:
            params["tags"] = tags
        return self._request("GET", "/docs/list", params=params)

    def search(
        self,
        query: str,
        context_id: str,
        k: int = 3,
        tags: list[str] | None = None,
    ) -> list[dict]:
        params: dict[str, Any] = {"query": query, "context_id": context_id, "k": k}
        if tags:
            params["tags"] = tags
        return self._request("GET", "/docs/search", params=params)

    def count(self, context_id: str, tags: list[str] | None = None) -> dict:
        params: dict[str, Any] = {"context_id": context_id}
        if tags:
            params["tags"] = tags
        return self._request("GET", "/docs/count", params=params)

    def update_doc(
        self, doc_id: str, payload: dict, context_id: str | None = None
    ) -> dict:
        params = {"context_id": context_id} if context_id else None
        return self._request(
            "PUT", f"/docs/update/{doc_id}", json=payload, params=params
        )

    def delete_doc(self, doc_id: str, context_id: str | None = None) -> None:
        params = {"context_id": context_id} if context_id else None
        self._request("DELETE", f"/docs/{doc_id}", params=params)

    def download(self, doc_id: str, context_id: str | None = None) -> tuple[bytes, str]:
        params = {"context_id": context_id} if context_id else None
        response = self._client.get(
            f"/docs/download/{doc_id}", params=params, headers=self._headers()
        )
        self._handle(response)
        disposition = response.headers.get("content-disposition", "")
        match = re.search(r'filename="?([^";]+)"?', disposition)
        filename = match.group(1) if match else f"arquivo-{doc_id}"
        return response.content, filename
