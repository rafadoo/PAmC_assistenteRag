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


PROMPT_VERSION = "generation-budget-v1"
MARKDOWN_FORMAT_INSTRUCTION = (
    "Formate a resposta em Markdown estruturado, usando títulos, listas, "
    "negrito e blocos de código quando fizer sentido."
)
PROMPT_RESERVE_TOKENS = 512
CHARS_PER_TOKEN = 2.5


def prompt_chars_budget(settings: Settings | None = None) -> int:
    """Orçamento conservador de caracteres para o prompt completo."""
    cfg = settings or get_settings()
    tokens = cfg.ollama_num_ctx - cfg.ollama_num_predict - PROMPT_RESERVE_TOKENS
    return int(max(0, tokens) * CHARS_PER_TOKEN)


def build_prompt(
    context: Context,
    question: str,
    hits: list[SearchHit],
    settings: Settings | None = None,
) -> str:
    """Monta o prompt com persona, contexto recuperado e restrição de fonte."""
    budget = prompt_chars_budget(settings)
    inicio = (
        f"{context.system_prompt}\n\n"
        "Use APENAS as informações abaixo para responder. "
        "Se a resposta não estiver na base, diga que não sabe.\n"
        f"{MARKDOWN_FORMAT_INSTRUCTION}\n"
        "---\n"
    )
    fim = f"\n---\nPergunta: {question}\n"
    usado = len(inicio) + len(fim)
    if usado > budget:
        raise AppError(422, "Pergunta e instruções excedem o orçamento de contexto")

    trechos: list[str] = []
    for hit in hits:
        separador = "\n\n" if trechos else ""
        restante = budget - usado - len(separador)
        if restante <= 0:
            break
        origem = [f"Título: {hit.title}"]
        source_page = getattr(hit, "source_page", None)
        if source_page is not None:
            origem.append(f"Página: {source_page}")
        trecho = " | ".join(origem) + "\n" + hit.content
        if len(trecho) > restante:
            trecho = trecho[:restante].rstrip()
        trechos.append(trecho)
        usado += len(separador) + len(trecho)
    return inicio + "\n\n".join(trechos) + fim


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

    def _payload(self, prompt: str, model: str | None, stream: bool) -> dict:
        return {
            "model": model or self.settings.ollama_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": stream,
            "options": {
                "num_ctx": self.settings.ollama_num_ctx,
                "num_predict": self.settings.ollama_num_predict,
            },
            "think": self.settings.ollama_think,
        }

    @staticmethod
    def _validate_completion(done_reason: str | None, content: str) -> None:
        if done_reason != "stop" or not content.strip():
            raise AppError(502, "Resposta incompleta do modelo")

    async def ask(self, prompt: str, model: str | None = None) -> str:
        payload = self._payload(prompt, model, stream=False)
        try:
            response = await self._client.post("/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise AppError(504, "Modelo não respondeu no tempo limite") from exc
        except httpx.HTTPError as exc:
            raise AppError(502, "Falha ao comunicar com o modelo") from exc
        if response.status_code != 200:
            raise AppError(502, "Falha ao gerar resposta")
        try:
            data = response.json()
            content = self._content(data)
            done_reason = data.get("done_reason")
        except (ValueError, AttributeError) as exc:
            raise AppError(502, "Resposta inválida do modelo") from exc
        self._validate_completion(done_reason, content)
        return content

    async def stream(self, prompt: str, model: str | None = None) -> AsyncIterator[str]:
        payload = self._payload(prompt, model, stream=True)
        collected: list[str] = []
        done_reason: str | None = None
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
                    reason = data.get("done_reason")
                    if reason:
                        done_reason = reason
                    token = self._content(data)
                    if token:
                        collected.append(token)
                        yield token
        except httpx.TimeoutException as exc:
            raise AppError(504, "Modelo não respondeu no tempo limite") from exc
        except httpx.HTTPError as exc:
            raise AppError(502, "Falha ao comunicar com o modelo") from exc
        self._validate_completion(done_reason, "".join(collected))

    async def aclose(self) -> None:
        await self._client.aclose()


def get_llm_client() -> OllamaClient:
    """Dependency injetável (substituída nos testes)."""
    return OllamaClient()
