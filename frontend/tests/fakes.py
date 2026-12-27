"""Cliente falso para testes de interface."""

from __future__ import annotations

from typing import Any

from frontend.api_client import ApiError


class FakeApiClient:
    """Implementa a mesma superfície de `ApiClient` com dados determinísticos."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.contexts: list[dict] = [
            {
                "slug": "erp",
                "name": "Assistente ERP",
                "model": "llama3",
                "is_active": True,
                "system_prompt": "Você é um assistente do ERP.",
            },
            {
                "slug": "specs-sdd",
                "name": "Specs",
                "model": "llama3",
                "is_active": True,
                "system_prompt": "Você é um assistente de SDD.",
            },
        ]
        self.docs: list[dict] = [
            {
                "doc_id": "doc-1",
                "title": "Cadastro",
                "tags": ["cliente"],
                "is_file": True,
                "filename": "clientes.txt",
                "source_type": "file",
                "context_id": "erp",
            }
        ]
        self.token = kwargs.get("token")
        self.calls: list[tuple[str, dict]] = []
        self.ask_tokens = [
            "## Resumo\n\n",
            "- **Tema** do livro\n",
            "```python\nprint('olá')\n```\n",
        ]
        self.answers: dict[tuple[str, str], str] = {}
        self.questions: dict[tuple[str, str], str] = {}
        self.errors: dict[str, ApiError] = {}
        self.search_results: list[dict] = []

    def _check(self, method: str) -> None:
        self.calls.append((method, {}))
        if method in self.errors:
            raise self.errors[method]

    def health(self) -> dict:
        self.calls.append(("health", {}))
        if "health" in self.errors:
            raise self.errors["health"]
        return {
            "status": "ok",
            "default_model": "llama3",
            "default_context": "erp",
        }

    def list_contexts(self) -> list[dict]:
        self._check("list_contexts")
        return list(self.contexts)

    def create_context(self, payload: dict) -> dict:
        self.calls.append(("create_context", payload))
        if payload["slug"] in {item["slug"] for item in self.contexts}:
            raise ApiError(409, "Slug de contexto já existente")
        self.contexts.append(payload)
        return payload

    def update_context(self, slug: str, payload: dict) -> dict:
        self.calls.append(("update_context", {"slug": slug, **payload}))
        return {**payload, "slug": slug}

    def delete_context(self, slug: str) -> None:
        self.calls.append(("delete_context", {"slug": slug}))
        if slug == "erp":
            raise ApiError(409, "O contexto padrão não pode ser removido")
        self.contexts = [item for item in self.contexts if item["slug"] != slug]

    def history(self, session_id: str, context_id: str | None = None) -> dict:
        self.calls.append(
            ("history", {"session_id": session_id, "context_id": context_id})
        )
        key = (session_id, context_id or "erp")
        if key in self.answers:
            return {
                "session_id": session_id,
                "context_id": context_id or "erp",
                "messages": [
                    {"role": "user", "text": self.questions[key]},
                    {"role": "assistant", "text": self.answers[key]},
                ],
            }
        text = f"mensagem de {context_id}"
        return {
            "session_id": session_id,
            "context_id": context_id or "erp",
            "messages": [
                {"role": "user", "text": text},
                {"role": "assistant", "text": f"resposta de {context_id}"},
            ],
        }

    def ask_stream(self, payload: dict):
        self.calls.append(("ask_stream", payload))
        if "ask_stream" in self.errors:
            raise self.errors["ask_stream"]
        key = (payload["session_id"], payload.get("context_id") or "erp")
        self.questions[key] = payload["question"]
        self.answers[key] = "".join(self.ask_tokens)
        for token in self.ask_tokens:
            yield token

    def upload_text(self, payload: dict) -> dict:
        self.calls.append(("upload_text", payload))
        if "upload_text" in self.errors:
            raise self.errors["upload_text"]
        return {"doc_id": "doc-novo"}

    def upload_file(
        self,
        filename: str,
        data: bytes,
        title: str,
        tags: list[str],
        context_id: str,
    ) -> dict:
        self.calls.append(
            (
                "upload_file",
                {
                    "filename": filename,
                    "data": data,
                    "title": title,
                    "tags": tags,
                    "context_id": context_id,
                },
            )
        )
        return {"doc_id": "doc-arquivo"}

    def list_docs(
        self,
        context_id: str,
        page: int = 1,
        page_size: int = 10,
        tags: list[str] | None = None,
    ) -> dict:
        self.calls.append(
            (
                "list_docs",
                {
                    "context_id": context_id,
                    "page": page,
                    "page_size": page_size,
                    "tags": tags,
                },
            )
        )
        return {"items": self.docs, "total": len(self.docs), "page": page}

    def count(self, context_id: str, tags: list[str] | None = None) -> dict:
        self.calls.append(("count", {"context_id": context_id, "tags": tags}))
        return {"total_docs": len(self.docs), "count_by_tag": {"cliente": 1}}

    def search(
        self, query: str, context_id: str, k: int = 3, tags: list[str] | None = None
    ) -> list[dict]:
        self.calls.append(
            (
                "search",
                {
                    "query": query,
                    "context_id": context_id,
                    "k": k,
                    "tags": tags,
                },
            )
        )
        return self.search_results

    def update_doc(
        self, doc_id: str, payload: dict, context_id: str | None = None
    ) -> dict:
        self.calls.append(
            ("update_doc", {"doc_id": doc_id, "payload": payload, "context_id": context_id})
        )
        return payload

    def delete_doc(self, doc_id: str, context_id: str | None = None) -> None:
        self.calls.append(("delete_doc", {"doc_id": doc_id, "context_id": context_id}))
        self.docs = [item for item in self.docs if item["doc_id"] != doc_id]

    def download(self, doc_id: str, context_id: str | None = None) -> tuple[bytes, str]:
        self.calls.append(("download", {"doc_id": doc_id, "context_id": context_id}))
        return b"conteudo", "clientes.txt"
