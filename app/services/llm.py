"""Cliente Ollama assíncrono e montagem do prompt por contexto."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx
from fastapi import Depends

from app.config import Settings, get_settings
from app.errors import AppError
from app.infra.models import Context
from app.infra.vector_repo import SearchHit


PROMPT_VERSION = "markdown-formatting-v1"
MARKDOWN_FORMAT_INSTRUCTION = (
    "Formate a resposta em Markdown estruturado, usando títulos, listas, "
    "negrito e blocos de código quando fizer sentido."
)


def build_prompt(context: Context, question: str, hits: list[SearchHit]) -> str:
    """Monta o prompt com persona, contexto recuperado e restrição de fonte."""
    trechos: list[str] = []
    for hit in hits:
        origem = [f"Título: {hit.title}"]
        source_page = getattr(hit, "source_page", None)
        if source_page is not None:
            origem.append(f"Página: {source_page}")
        trechos.append(" | ".join(origem) + "\n" + hit.content)
    return (
        f"{context.system_prompt}\n\n"
        "Use APENAS as informações abaixo para responder. "
        "Se a resposta não estiver na base, diga que não sabe.\n"
        f"{MARKDOWN_FORMAT_INSTRUCTION}\n"
        "---\n"
        + "\n\n".join(trechos)
        + "\n---\n"
        f"Pergunta: {question}\n"
    )


class OllamaClient:
    """Chamadas ao `/api/chat` com timeout e streaming assíncrono."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = httpx.AsyncClient(
            base_url=self.settings.ollama_host,
            timeout=self.settings.ollama_timeout_s,
        )

    @staticmethod
    def _content(payload: dict) -> str:
        return str(payload.get("message", {}).get("content", ""))

    async def ask(self, prompt: str, model: str | None = None) -> str:
        payload = {
            "model": model or self.settings.ollama_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        try:
            response = await self._client.post("/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise AppError(504, "Modelo não respondeu no tempo limite") from exc
        except httpx.HTTPError as exc:
            raise AppError(502, "Falha ao comunicar com o modelo") from exc
        if response.status_code != 200:
            raise AppError(502, "Falha ao gerar resposta")
        try:
            return self._content(response.json())
        except (ValueError, AttributeError) as exc:
            raise AppError(502, "Resposta inválida do modelo") from exc

    async def stream(self, prompt: str, model: str | None = None) -> AsyncIterator[str]:
        payload = {
            "model": model or self.settings.ollama_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        try:
            async with self._client.stream("POST", "/api/chat", json=payload) as response:
                if response.status_code != 200:
                    raise AppError(502, "Falha ao gerar resposta")
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    token = self._content(data)
                    if token:
                        yield token
        except httpx.TimeoutException as exc:
            raise AppError(504, "Modelo não respondeu no tempo limite") from exc
        except httpx.HTTPError as exc:
            raise AppError(502, "Falha ao comunicar com o modelo") from exc

    async def aclose(self) -> None:
        await self._client.aclose()


def get_llm_client() -> OllamaClient:
    """Dependency injetável (substituída nos testes)."""
    return OllamaClient()
