"""Testes de migração do Chroma com idempotência e descarte de inválidos."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from sqlalchemy import select

from app.config import get_settings
from app.infra.db import SessionLocal
from app.infra.models import Document, MigrationRecord
from scripts.migrate_chroma_to_pg import migrate
from tests.conftest import fake_embedder, _auth


def test_migration_skips_invalid_legacy_record_and_is_idempotent(db_session, tmp_path):
    chroma_dir = tmp_path / "db_docs"
    shutil.copytree("db_docs", chroma_dir)

    report_path = tmp_path / "report.json"
    first = migrate(str(chroma_dir), lambda: SessionLocal(), fake_embedder, str(report_path))
    assert first["imported"] == 0
    assert first["skipped"] >= 1
    assert json.loads(report_path.read_text()) == first

    second = migrate(str(chroma_dir), lambda: SessionLocal(), fake_embedder, str(report_path))
    assert second["imported"] == 0
    assert second["skipped"] == 0
    assert db_session.scalar(select(MigrationRecord).where(
        MigrationRecord.status == "skipped"
    )) is not None


def test_migration_imports_valid_document_and_tags(db_session, tmp_path, monkeypatch):
    from chromadb import PersistentClient
    from chromadb.config import Settings as ChromaSettings

    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path / "uploads"))
    source_file = tmp_path / "orig.txt"
    source_file.write_text("cliente cadastrado no sistema", encoding="utf-8")

    chroma_dir = tmp_path / "chroma"
    client = PersistentClient(
        path=str(chroma_dir), settings=ChromaSettings(anonymized_telemetry=False)
    )
    collection = client.create_collection("langchain", embedding_function=None)
    collection.add(
        ids=["legacy-ok"],
        documents=["cliente cadastrado no sistema"],
        metadatas=[
            {
                "id": "legacy-ok",
                "title": "Legado",
                "tags": "cliente, erp",
                "file_path": str(source_file),
            }
        ],
        embeddings=[[0.0] * 768],
    )

    report = migrate(
        str(chroma_dir),
        lambda: SessionLocal(),
        fake_embedder,
        str(tmp_path / "report.json"),
    )
    assert report["imported"] == 1
    document = db_session.scalar(select(Document).where(Document.title == "Legado"))
    assert document.tags == ["cliente", "erp"]
    assert document.storage_path and Path(document.storage_path).exists()
