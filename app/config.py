"""Configuração centralizada da aplicação via variáveis de ambiente."""

from __future__ import annotations

import re
from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parâmetros obrigatórios e opcionais da API.

    A ausência de `API_TOKEN` ou `DATABASE_URL` aborta a inicialização,
    evitando uma API aberta ou apontando para um banco inexistente.
    """

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    api_token: str = Field(min_length=1)
    database_url: str = Field(min_length=1)
    ollama_host: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3.5:9b"
    embedding_model: str = "nomic-embed-text"
    embedding_dim: int = 768
    default_context_id: str = "erp"
    default_k: int = 3
    chunk_size: int = 1000
    chunk_overlap: int = 150
    max_upload_mb: int = 20
    ollama_timeout_s: float = 900.0
    ollama_num_ctx: int = Field(default=8192, ge=1024)
    ollama_num_predict: int = Field(default=2048, ge=1)
    ollama_think: bool = False
    whisper_model: str = "base"
    upload_dir: str = "uploaded_files"
    migration_report_path: str = "migration_report.json"

    @field_validator("embedding_dim")
    @classmethod
    def validate_embedding_dim(cls, value: int) -> int:
        if value != 768:
            raise ValueError("a dimensão de embedding suportada é 768")
        return value

    @field_validator("chunk_overlap")
    @classmethod
    def validate_chunk_overlap(cls, value: int, info) -> int:
        size = info.data.get("chunk_size", 1)
        if value < 0 or value >= size:
            raise ValueError("chunk_overlap deve ser menor que chunk_size")
        return value

    @model_validator(mode="after")
    def validate_generation_budget(self) -> "Settings":
        if self.ollama_num_predict + 512 >= self.ollama_num_ctx:
            raise ValueError(
                "ollama_num_predict deve deixar margem de 512 tokens em ollama_num_ctx"
            )
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def safe_database_url(self) -> str:
        """URL sem credenciais, segura para logs e health check."""
        return re.sub(r"(?<=://)[^:/@]+(?::[^@]*)?@", "***@", self.database_url)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
