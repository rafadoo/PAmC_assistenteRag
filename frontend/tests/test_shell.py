"""Testes de shell, token e tratamento de erros."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

from frontend.api_client import ApiError
from frontend.app import render_shell
from frontend.tests.fakes import FakeApiClient


def test_app_file_runs_without_pythonpath():
    """Executa o arquivo como o Streamlit faz, sem a raiz no sys.path."""
    repo = Path(__file__).resolve().parents[2]
    script = """
import sys
from pathlib import Path

root = Path.cwd().resolve()
sys.path[:] = [p for p in sys.path if Path(p or '.').resolve() != root]

from streamlit.testing.v1 import AppTest
at = AppTest.from_file('frontend/app.py').run()
assert not at.exception, [item.value for item in at.exception]
assert any(campo.label == 'Token da API' for campo in at.text_input)
print('OK')
"""
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout


def test_token_field_and_areas_are_displayed():
    at = AppTest.from_function(render_shell).run()
    assert not at.exception
    assert any(campo.label == "Token da API" for campo in at.text_input)
    areas = [radio.label for radio in at.radio]
    assert "Área" in areas
    assert at.radio[0].value in ("Chat", "Documentos", "Contextos")


def test_token_is_restored_from_browser(monkeypatch):
    monkeypatch.setattr("frontend.api_client.ApiClient", lambda **_: FakeApiClient())
    monkeypatch.setattr(
        "frontend.components.token_storage.read_or_write_token",
        lambda token: "token-restaurado" if not token else token,
    )
    at = AppTest.from_function(render_shell).run()
    at.run()
    assert at.session_state["api_token"] == "token-restaurado"


def test_sidebar_shows_api_status(monkeypatch):
    fake = FakeApiClient()
    monkeypatch.setattr("frontend.api_client.ApiClient", lambda **_: fake)
    at = AppTest.from_function(render_shell).run()
    assert any("API disponível" in item.value for item in at.caption)

    unavailable = FakeApiClient()
    unavailable.errors["health"] = ApiError(502, "API indisponível")
    monkeypatch.setattr("frontend.api_client.ApiClient", lambda **_: unavailable)
    at = AppTest.from_function(render_shell).run()
    assert any("API indisponível" in item.value for item in at.caption)


def test_401_clears_token(monkeypatch):
    fake = FakeApiClient()
    fake.errors["list_contexts"] = ApiError(401, "Token inválido")
    monkeypatch.setattr("frontend.api_client.ApiClient", lambda **_: fake)

    at = AppTest.from_function(render_shell)
    at.session_state["api_token"] = "token-invalido"
    at.session_state["token_input"] = "token-invalido"
    at.run()

    assert at.session_state["api_token"] == ""
    assert any("Sessão expirada" in item.value for item in at.warning)


def test_error_is_readable(monkeypatch):
    fake = FakeApiClient()
    fake.errors["list_contexts"] = ApiError(500, "Erro interno do servidor")
    monkeypatch.setattr("frontend.api_client.ApiClient", lambda **_: fake)

    at = AppTest.from_function(render_shell)
    at.session_state["api_token"] = "token"
    at.run()

    assert any("Erro interno do servidor" in item.value for item in at.error)
    assert not any("Traceback" in item.value for item in at.error)
