"""Testes de chat, cache, histórico e streaming."""

from __future__ import annotations

import asyncio

import httpx

from app.infra.db import SessionLocal
from app.services.contexts import seed_contexts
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

    sse = client_with_fakes.post(
        "/chat/ask-stream-sse", json=_payload(), headers=_auth()
    )
    assert sse.status_code == 200
    assert sse.text == "data: res\n\ndata: posta\n\n"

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
