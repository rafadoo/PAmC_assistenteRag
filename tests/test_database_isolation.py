"""Regressões do isolamento do banco de testes e do guard de DDL destrutivo."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from app.infra.db import Base, engine as app_engine
from tests.conftest import assert_test_database, db_session

PROD_URL = (
    "postgresql+psycopg://prod_user:SENHA_FICTICIA_NAO_EXPOSED@"
    "db.producao.internal:5432/fastapi_chat"
)
TEST_URL = "postgresql+psycopg://test@127.0.0.1:55432/fastapi_chat_test"
ROOT = Path(__file__).resolve().parent.parent


def _forbid_ddl(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args, **kwargs) -> None:
        raise AssertionError("DDL destrutivo não deveria ser executado")

    monkeypatch.setattr(Base.metadata, "drop_all", fail)
    monkeypatch.setattr(Base.metadata, "create_all", fail)
    monkeypatch.setattr(app_engine, "connect", fail)


def test_guard_bloqueia_producao_antes_de_ddl_sem_expor_senha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _forbid_ddl(monkeypatch)
    with pytest.raises(RuntimeError) as exc_info:
        assert_test_database(create_engine(PROD_URL))
    message = str(exc_info.value)
    assert "SENHA_FICTICIA_NAO_EXPOSED" not in message
    assert "prod_user" not in message
    assert "postgresql+psycopg://" not in message


def test_fixture_db_session_bloqueia_producao_antes_de_conectar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _forbid_ddl(monkeypatch)
    monkeypatch.setattr(app_engine, "url", create_engine(PROD_URL).url)
    with pytest.raises(RuntimeError) as exc_info:
        next(db_session.__wrapped__())
    assert "SENHA_FICTICIA_NAO_EXPOSED" not in str(exc_info.value)


def test_guard_aceita_banco_local_de_teste() -> None:
    assert_test_database(create_engine(TEST_URL))
    assert_test_database(
        create_engine("postgresql+psycopg://test@localhost:5433/outro_banco_test")
    )


@pytest.mark.parametrize(
    "url",
    [
        PROD_URL,
        "postgresql+psycopg://test@db.remoto.internal:55432/fastapi_chat_test",
        "postgresql+psycopg://test@127.0.0.1:5432/fastapi_chat",
    ],
)
def test_guard_rejeita_alvos_fora_da_regra(url: str) -> None:
    with pytest.raises(RuntimeError) as exc_info:
        assert_test_database(create_engine(url))
    assert "postgresql+psycopg://" not in str(exc_info.value)


@pytest.mark.parametrize(
    ("env_overrides", "expected_url"),
    [
        ({}, TEST_URL),
        (
            {"TEST_DATABASE_URL": "postgresql+psycopg://test@127.0.0.1:55432/outro_test"},
            "postgresql+psycopg://test@127.0.0.1:55432/outro_test",
        ),
    ],
)
def test_engine_usa_banco_de_testes_mesmo_com_database_url_producao(
    env_overrides: dict[str, str], expected_url: str
) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = PROD_URL
    env.pop("TEST_DATABASE_URL", None)
    env.update(env_overrides)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import tests.conftest; "
            "from app.infra.db import engine, settings; "
            "print(settings.database_url); print(engine.url)",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    lines = result.stdout.strip().splitlines()
    assert lines == [expected_url, expected_url]
