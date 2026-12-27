"""Testes de chat, cache, histórico e streaming."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import httpx

from app.infra.db import SessionLocal
from app.services.contexts import seed_contexts
from app.services.llm import MARKDOWN_FORMAT_INSTRUCTION, build_prompt
from tests.conftest import _auth


def _ask(client, question="Como cadastrar cliente?", context_id=None, session="s1"):
    payload = {
        "session_id": session,
        "user_id": "USER01",
        "question": question,
    }
    if context_id:
        payload["context_id"] = context_id
    return client.post("/chat/ask", json=payload, headers=_auth())


def test_ask_uses_context_persona_and_rag(client_with_fakes, fakes):
    client_with_fakes.post(
        "/docs/upload",
        json={
            "title": "Specs",
            "content": "Apenas neste contexto: regras de specs SDD.",
            "tags": ["specs"],
            "context_id": "specs-sdd",
        },
        headers=_auth(),
    )
    response = _ask(client_with_fakes, context_id="specs-sdd")
    assert response.status_code == 200
    assert response.json()["answer"] == "resposta-1"
    assert response.json()["context_id"] == "specs-sdd"

    prompt = fakes.calls[0]
    assert "Spec-Driven Development" in prompt
    assert "regras de specs SDD" in prompt


def test_cache_hit_and_invalidation_after_document_change(client_with_fakes, fakes):
    assert _ask(client_with_fakes).status_code == 200
    assert _ask(client_with_fakes).status_code == 200
    assert len(fakes.calls) == 1

    client_with_fakes.post(
        "/docs/upload",
        json={"title": "Novo", "content": "cliente atualizado", "tags": []},
        headers=_auth(),
    )
    assert _ask(client_with_fakes).status_code == 200
    assert len(fakes.calls) == 2


def test_history_is_scoped_by_context(client_with_fakes):
    assert _ask(client_with_fakes, context_id="erp", session="mesma").status_code == 200
    assert (
        _ask(client_with_fakes, context_id="specs-sdd", session="mesma").status_code
        == 200
    )

    erp = client_with_fakes.get(
        "/chat/history/mesma", params={"context_id": "erp"}, headers=_auth()
    ).json()
    specs = client_with_fakes.get(
        "/chat/history/mesma", params={"context_id": "specs-sdd"}, headers=_auth()
    ).json()
    assert [item["text"] for item in erp["messages"]] == [
        "Como cadastrar cliente?",
        "resposta-1",
    ]
    assert [item["text"] for item in specs["messages"]] == [
        "Como cadastrar cliente?",
        "resposta-2",
    ]


def test_streaming_endpoints_record_history(client_with_fakes, fakes):
    response = client_with_fakes.post("/chat/ask-stream", json=_payload(), headers=_auth())
    assert response.status_code == 200
    assert response.text == "resposta"
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"

    sse = client_with_fakes.post(
        "/chat/ask-stream-sse", json=_payload(), headers=_auth()
    )
    assert sse.status_code == 200
    assert sse.text == 'data: "res"\n\ndata: "posta"\n\n'

    history = client_with_fakes.get("/chat/history/s1", headers=_auth()).json()
    assert len(history["messages"]) == 4
    assert all("Spec-Driven" in call or "ERP" in call for call in fakes.calls)


def _payload():
    return {"session_id": "s1", "user_id": "USER01", "question": "Como cadastrar cliente?"}


def test_streaming_does_not_block_other_requests(fakes, db_session):
    seed_contexts(lambda: SessionLocal())
    gate = asyncio.Event()
    fakes.stream_gate = gate

    async def scenario() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            async def consume() -> str:
                async with ac.stream(
                    "POST", "/chat/ask-stream", json=_payload(), headers=_auth()
                ) as response:
                    return "".join([chunk async for chunk in response.aiter_text()])

            task = asyncio.create_task(consume())
            await asyncio.wait_for(fakes.stream_started.wait(), timeout=5)
            health = await ac.get("/health")
            assert health.status_code == 200
            assert not task.done()
            gate.set()
            assert await asyncio.wait_for(task, timeout=5) == "resposta"

    from apiERP import app

    asyncio.run(scenario())


def test_env_model_overrides_persisted_context_model(client_with_fakes, fakes):
    from app.config import get_settings

    env_model = get_settings().ollama_model
    assert env_model == "llama3"
    updated = client_with_fakes.put(
        "/contexts/erp", json={"model": "llamaText:latest"}, headers=_auth()
    )
    assert updated.status_code == 200
    assert updated.json()["model"] == "llamaText:latest"

    assert _ask(client_with_fakes).status_code == 200
    assert fakes.models[-1] == env_model

    for endpoint in ("/chat/ask-stream", "/chat/ask-stream-sse"):
        response = client_with_fakes.post(
            endpoint, json=_payload(), headers=_auth()
        )
        assert response.status_code == 200
        assert fakes.models[-1] == env_model

    health = client_with_fakes.get("/health").json()
    assert health["default_model"] == env_model == fakes.models[-1]


def test_explicit_request_model_overrides_env_model(client_with_fakes, fakes):
    payload = {**_payload(), "model": "modelo-explicito:latest"}
    response = client_with_fakes.post("/chat/ask", json=payload, headers=_auth())
    assert response.status_code == 200
    assert fakes.models[-1] == "modelo-explicito:latest"


def test_prompt_includes_markdown_instruction_and_source_metadata(
    client_with_fakes, fakes
):
    client_with_fakes.post(
        "/docs/upload",
        json={
            "title": "Manual de cadastro",
            "content": "Passo 1: abrir o formulário.",
            "tags": [],
        },
        headers=_auth(),
    )
    assert _ask(client_with_fakes).status_code == 200
    prompt = fakes.calls[0]
    assert MARKDOWN_FORMAT_INSTRUCTION in prompt
    assert "Título: Manual de cadastro" in prompt

    hit = SimpleNamespace(
        title="Manual", source_page=7, content="Texto da página sete."
    )
    direct = build_prompt(SimpleNamespace(system_prompt="Persona"), "Pergunta?", [hit])
    assert "Título: Manual" in direct
    assert "Página: 7" in direct
    assert "Texto da página sete." in direct


def test_sse_preserves_multiline_markdown_tokens(client_with_fakes, fakes):
    tokens = ['## Resumo\n\n', '- **Ponto "A"** com açento\n', "  espaços  "]

    async def multiline_stream(prompt, model=None):
        for token in tokens:
            yield token

    fakes.stream = multiline_stream
    response = client_with_fakes.post(
        "/chat/ask-stream-sse", json=_payload(), headers=_auth()
    )
    assert response.status_code == 200
    received = [
        json.loads(line[5:])
        for line in response.text.splitlines()
        if line.startswith("data:")
    ]
    assert received == tokens
    history = client_with_fakes.get("/chat/history/s1", headers=_auth()).json()
    assert history["messages"][-1]["text"] == "".join(tokens)


def test_cache_invalidated_by_prompt_version(monkeypatch, client_with_fakes, fakes):
    assert _ask(client_with_fakes).status_code == 200
    assert _ask(client_with_fakes).status_code == 200
    assert len(fakes.calls) == 1

    monkeypatch.setattr("app.services.chat.PROMPT_VERSION", "markdown-formatting-v2")
    assert _ask(client_with_fakes).status_code == 200
    assert len(fakes.calls) == 2

