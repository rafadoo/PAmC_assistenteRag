"""Extração de texto de documentos e transcrição de áudio."""

from __future__ import annotations

import io
import os
import tempfile
import threading
from dataclasses import dataclass
from functools import lru_cache

from app.config import get_settings
from app.errors import AppError

_WHISPER_SEMAPHORE = threading.Semaphore(1)


@dataclass(frozen=True)
class ExtractedText:
    """Texto extraído e, quando disponível, páginas de origem."""

    text: str
    pages: list[str] | None = None


@lru_cache(maxsize=1)
def _load_whisper(model_name: str):
    """Carrega o modelo Whisper apenas quando um áudio é processado."""
    import whisper

    return whisper.load_model(model_name)


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AppError(422, "Arquivo de texto não está em UTF-8 válido") from exc


def _extract_doc_with_olefile(path: str) -> str:
    """Fallback sem textract: lê o fluxo WordDocument de arquivos OLE."""
    import re

    import olefile

    if not olefile.isOleFile(path):
        raise AppError(422, "Arquivo .doc inválido")
    ole = olefile.OleFileIO(path)
    try:
        stream = ole.openstream("WordDocument").read()
    finally:
        ole.close()

    text = stream.decode("utf-16-le", errors="ignore")
    parts = re.findall(r"[\w\s.,;:!?()\-]{4,}", text)
    content = " ".join(parts).strip()
    if not content:
        content = " ".join(
            re.findall(r"[\w\s.,;:!?()\-]{4,}", stream.decode("latin-1", errors="ignore"))
        ).strip()
    if not content:
        raise AppError(422, "Não foi possível extrair texto do arquivo .doc")
    return content


def _extract_doc(data: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".doc", delete=False) as temp:
        temp.write(data)
        path = temp.name
    try:
        try:
            import textract

            return textract.process(path).decode("utf-8", errors="replace")
        except ImportError:
            return _extract_doc_with_olefile(path)
        except AppError:
            raise
        except Exception as exc:
            raise AppError(422, "Falha ao extrair texto do arquivo .doc") from exc
    finally:
        os.unlink(path)


def _extract_audio(data: bytes, suffix: str) -> str:
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp:
        temp.write(data)
        path = temp.name
    try:
        with _WHISPER_SEMAPHORE:
            model = _load_whisper(get_settings().whisper_model)
            result = model.transcribe(path)
        return str(result.get("text", "")).strip()
    except Exception as exc:
        raise AppError(422, "Falha na transcrição do áudio") from exc
    finally:
        os.unlink(path)


def extract_text(data: bytes, suffix: str) -> ExtractedText:
    """Extrai texto conforme a extensão; chamada fora do event loop."""
    suffix = suffix.lower()
    if suffix == ".txt":
        return ExtractedText(text=_decode(data))

    if suffix == ".docx":
        try:
            import docx

            document = docx.Document(io.BytesIO(data))
            return ExtractedText(
                text="\n".join(paragraph.text for paragraph in document.paragraphs)
            )
        except Exception as exc:
            raise AppError(422, "Falha ao ler arquivo .docx") from exc

    if suffix == ".doc":
        return ExtractedText(text=_extract_doc(data))

    if suffix == ".pdf":
        try:
            import PyPDF2

            reader = PyPDF2.PdfReader(io.BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            return ExtractedText(text="\n".join(pages), pages=pages)
        except Exception as exc:
            raise AppError(422, "Falha ao ler arquivo PDF") from exc

    if suffix in {".mp3", ".wav", ".m4a"}:
        return ExtractedText(text=_extract_audio(data, suffix))

    raise AppError(400, "Formato de arquivo não suportado")
