"""Smoke test do entrypoint e validação de configuração."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsConfigDict

from app.config import Settings


class IsolatedSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def test_app_import_and_health(client):
    from apiERP import app

    assert app is not None
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    assert "ollama_host" not in body
    assert "database_url" not in body


def test_settings_fail_fast_without_token(monkeypatch):
    monkeypatch.delenv("API_TOKEN", raising=False)
    with pytest.raises(ValidationError):
        IsolatedSettings()
