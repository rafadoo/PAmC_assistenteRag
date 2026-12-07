"""Persistência segura de arquivos enviados."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from app.config import Settings, get_settings
from app.errors import AppError

ALLOWED_EXTENSIONS = frozenset(
    {".txt", ".docx", ".doc", ".pdf", ".mp3", ".wav", ".m4a"}
)


def sanitize_filename(filename: str | None) -> tuple[str, str]:
    """Valida o nome original e retorna (nome_base, extensão)."""
    if not filename or "/" in filename or "\\" in filename:
        raise AppError(400, "Nome de arquivo inválido")
    base = Path(filename).name
    if base in {"", ".", ".."}:
        raise AppError(400, "Nome de arquivo inválido")
    suffix = Path(base).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise AppError(400, "Formato de arquivo não suportado")
    return base, suffix


def max_bytes(settings: Settings | None = None) -> int:
    return (settings or get_settings()).max_upload_bytes


def save_upload(
    filename: str | None,
    data: bytes,
    settings: Settings | None = None,
) -> tuple[str, str]:
    """Grava o arquivo com nome gerado e devolve (caminho, nome original)."""
    settings = settings or get_settings()
    if len(data) > settings.max_upload_bytes:
        raise AppError(413, "Arquivo excede o tamanho máximo permitido")
    base, suffix = sanitize_filename(filename)
    directory = Path(settings.upload_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid4().hex}{suffix}"
    path.write_bytes(data)
    return str(path), base


def resolve_stored_path(storage_path: str, settings: Settings | None = None) -> Path:
    """Garante que o caminho persistido permanece dentro de UPLOAD_DIR."""
    settings = settings or get_settings()
    root = Path(settings.upload_dir).resolve()
    path = Path(storage_path).resolve()
    if not path.is_relative_to(root):
        raise AppError(404, "Arquivo não encontrado")
    return path


def delete_stored_file(storage_path: str | None, settings: Settings | None = None) -> None:
    """Remove o arquivo físico quando ele existe e é seguro."""
    if not storage_path:
        return
    try:
        resolve_stored_path(storage_path, settings).unlink(missing_ok=True)
    except AppError:
        return
