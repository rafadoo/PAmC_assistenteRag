"""Fixtures de testes com PostgreSQL/pgvector real e integrações mockadas."""

from __future__ import annotations

import asyncio
import os

os.environ.setdefault("API_TOKEN", "test-token")
# Aplicada antes de qualquer import de apiERP/app.config/app.infra.db para que o
# engine congelado no import aponte sempre para o banco isolado de testes.
os.environ["DATABASE_URL"] = (
    os.getenv("TEST_DATABASE_URL")
    or "postgresql+psycopg://test@127.0.0.1:55432/fastapi_chat_test"
)
os.environ.setdefault("OLLAMA_HOST", "http://127.0.0.1:9")
os.environ.setdefault("OLLAMA_MODEL", "llama3")
os.environ.setdefault("DEFAULT_CONTEXT_ID", "erp")
os.environ.setdefault("UPLOAD_DIR", "uploaded_files")

from collections.abc import Iterator  # noqa: E402
from uuid import UUID  # noqa: E402

import pytest  # noqa: E402
from fastapi import Depends  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, text  # noqa: E402

from apiERP import app  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.infra.db import Base, SessionLocal, engine, get_db  # noqa: E402
from app.infra.vector_repo import VectorRepository, get_vector_repository  # noqa: E402
from app.services.llm import get_llm_client  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_upload_dir(tmp_path, monkeypatch):
    """Arquivos de teste nunca são gravados no diretório do projeto."""
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path / "uploads"))


def assert_test_database(engine: Engine) -> None:
    """Bloqueia DDL destrutivo quando o engine não aponta para banco de teste local.

    A mensagem expõe apenas host, porta e nome do banco, nunca credenciais.
    """
    url = engine.url
    host = url.host
    port = url.port
    database = url.database
    is_local_host = host in {"127.0.0.1", "localhost"}
    is_test_target = port == 55432 or bool(database and database.endswith("_test"))
    if not (is_local_host and is_test_target):
        raise RuntimeError(
            "DDL destrutivo bloqueado: alvo não é um banco de teste local "
            f"(host={host!r}, porta={port!r}, banco={database!r}). "
            "Configure TEST_DATABASE_URL para um banco local na porta 55432 "
            "ou com nome terminado em _test."
        )


@pytest.fixture
def db_session():
    """Banco isolado por teste, com schema criado do zero."""
    assert_test_database(engine)
    with engine.connect() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        connection.commit()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        yield session
    Base.metadata.drop_all(engine)


@pytest.fixture
def client(db_session) -> Iterator[TestClient]:
    """Cliente HTTP com lifespan ativo (seed de contextos)."""
    with TestClient(app) as test_client:
        yield test_client


def fake_embedder(texts: list[str]) -> list[list[float]]:
    """Embedding determinístico bag-of-words para testes sem Ollama."""
    import hashlib

    vectors: list[list[float]] = []
    for text in texts:
        vector = [0.0] * 768
        for word in text.lower().split():
            slot = int.from_bytes(hashlib.sha256(word.encode()).digest()[:4], "big") % 768
            vector[slot] += 1.0
        norm = sum(value * value for value in vector) ** 0.5
        vectors.append([value / norm for value in vector] if norm else vector)
    return vectors


class FakeLLM:
    """Substituto do cliente Ollama para testes de chat."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.models: list[str | None] = []
        self.answers: list[str] = []
        self.stream_started = asyncio.Event()
        self.stream_gate: asyncio.Event | None = None

    async def ask(self, prompt: str, model: str | None = None) -> str:
        self.calls.append(prompt)
        self.models.append(model)
        answer = f"resposta-{len(self.calls)}"
        self.answers.append(answer)
        return answer

    async def stream(self, prompt: str, model: str | None = None):
        self.calls.append(prompt)
        self.models.append(model)
        yield "res"
        self.stream_started.set()
        if self.stream_gate is not None:
            await self.stream_gate.wait()
        yield "posta"


@pytest.fixture
def fakes(db_session) -> FakeLLM:
    """Substitui embedder e LLM, mantendo o PostgreSQL real."""

    def fake_repo(db=Depends(get_db)) -> VectorRepository:
        return VectorRepository(db, embedder=fake_embedder)

    fake_llm = FakeLLM()
    app.dependency_overrides[get_vector_repository] = fake_repo
    app.dependency_overrides[get_llm_client] = lambda: fake_llm
    try:
        yield fake_llm
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client_with_fakes(fakes, db_session) -> Iterator[TestClient]:
    """Cliente HTTP com integrações externas mockadas."""
    with TestClient(app) as test_client:
        yield test_client


def context_id_of(client: TestClient, slug: str) -> UUID:
    """Obtém o UUID de um contexto pelo slug."""
    response = client.get(f"/contexts/{slug}", headers=_auth())
    assert response.status_code == 200
    return UUID(response.json()["id"])


def _auth() -> dict[str, str]:
    return {"Authorization": "Bearer test-token"}
