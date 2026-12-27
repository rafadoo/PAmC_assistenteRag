"""Testes de seed, fallback e CRUD de contextos."""

from __future__ import annotations

from sqlalchemy import func, select

from app.infra.db import SessionLocal
from app.infra.models import Context
from app.services.contexts import ContextService, seed_contexts
from tests.conftest import _auth


def test_seed_is_idempotent_and_preserves_customization(db_session):
    seed_contexts(lambda: SessionLocal())
    seed_contexts(lambda: SessionLocal())

    assert db_session.scalar(select(func.count()).select_from(Context)) == 5

    context = db_session.scalar(select(Context).where(Context.slug == "estudos"))
    context.system_prompt = "Prompt personalizado"
    db_session.commit()

    seed_contexts(lambda: SessionLocal())
    assert db_session.scalar(select(func.count()).select_from(Context)) == 5
    db_session.refresh(context)
    assert context.system_prompt == "Prompt personalizado"


def test_seed_uses_settings_model_and_preserves_customization(db_session):
    from app.config import Settings

    settings = Settings(
        api_token="test-token",
        database_url=str(db_session.get_bind().url),
        ollama_model="modelo-do-env:latest",
    )
    seed_contexts(lambda: SessionLocal(), settings)

    contexts = db_session.scalars(select(Context)).all()
    assert {context.slug for context in contexts} == {
        "erp",
        "specs-sdd",
        "estudos",
        "suporte",
        "audio-reunioes",
    }
    assert all(context.model == "modelo-do-env:latest" for context in contexts)

    estudos = db_session.scalar(select(Context).where(Context.slug == "estudos"))
    estudos.model = "modelo-personalizado:latest"
    db_session.commit()

    seed_contexts(lambda: SessionLocal(), settings)
    assert db_session.scalar(select(func.count()).select_from(Context)) == 5
    db_session.refresh(estudos)
    assert estudos.model == "modelo-personalizado:latest"


def test_fallback_to_default_context(db_session):
    seed_contexts(lambda: SessionLocal())
    assert ContextService(db_session).resolve(None).slug == "erp"


def test_context_crud_and_protection(client):
    response = client.get("/contexts", headers=_auth())
    assert response.status_code == 200
    assert {item["slug"] for item in response.json()} == {
        "erp",
        "specs-sdd",
        "estudos",
        "suporte",
        "audio-reunioes",
    }

    payload = {
        "slug": "juridico",
        "name": "Jurídico",
        "system_prompt": "Você é um assistente jurídico.",
    }
    response = client.post("/contexts", json=payload, headers=_auth())
    assert response.status_code == 201
    assert response.json()["slug"] == "juridico"

    response = client.post("/contexts", json=payload, headers=_auth())
    assert response.status_code == 409

    response = client.get("/contexts/juridico", headers=_auth())
    assert response.status_code == 200

    response = client.put(
        "/contexts/juridico",
        json={"system_prompt": "Nova persona"},
        headers=_auth(),
    )
    assert response.status_code == 200
    assert response.json()["system_prompt"] == "Nova persona"

    response = client.get("/contexts/inexistente", headers=_auth())
    assert response.status_code == 404

    response = client.delete("/contexts/erp", headers=_auth())
    assert response.status_code == 409

    response = client.delete("/contexts/juridico", headers=_auth())
    assert response.status_code == 204
    assert client.get("/contexts/juridico", headers=_auth()).status_code == 404
