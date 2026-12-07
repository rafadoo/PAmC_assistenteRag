"""Importação única do Chroma (db_docs) para PostgreSQL/pgvector.

Uso:
    DATABASE_URL=... API_TOKEN=... ./venv/bin/python scripts/migrate_chroma_to_pg.py \
        --chroma-dir db_docs --report migration_report.json

O script é idempotente por `source_id`: registros já importados ou ignorados
não são processados novamente. Dependências do Chroma são necessárias apenas
aqui, nunca em tempo de execução da API.
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.config import Settings, get_settings
from app.infra.file_store import save_upload
from app.infra.models import Context, Document, MigrationRecord
from app.infra.vector_repo import VectorRepository
from app.services.contexts import seed_contexts
from app.services.documents import make_chunks
from app.services.ingestion import ExtractedText
from app.utils import normalize_tags

SessionFactory = Callable[[], Session]


def _read_chroma(chroma_dir: str) -> list[dict]:
    """Lê a collection legada do Chroma sem usar a API da aplicação."""
    from chromadb import PersistentClient
    from chromadb.config import Settings as ChromaSettings

    client = PersistentClient(
        path=chroma_dir, settings=ChromaSettings(anonymized_telemetry=False)
    )
    try:
        collection = client.get_collection("langchain")
    except Exception:
        return []
    data = collection.get(include=["documents", "metadatas"])
    records: list[dict] = []
    for doc_id, document, metadata in zip(
        data.get("ids", []),
        data.get("documents", []) or [],
        data.get("metadatas", []) or [],
    ):
        records.append(
            {
                "chroma_id": str(doc_id),
                "content": document or "",
                "metadata": metadata or {},
            }
        )
    return records


def _legacy_tags(raw: object) -> list[str]:
    """Converte a tag legada 'a,b' em lista normalizada."""
    if isinstance(raw, list):
        return normalize_tags([str(item) for item in raw])
    if isinstance(raw, str):
        return normalize_tags(raw.split(","))
    return []


def _validate(record: dict) -> str | None:
    content = str(record["content"] or "")
    if not content.strip():
        return "conteúdo vazio"
    metadata = record["metadata"]
    file_path = metadata.get("file_path")
    if file_path and not Path(str(file_path)).exists():
        return "arquivo referenciado não existe"
    return None


def migrate(
    chroma_dir: str,
    session_factory: SessionFactory,
    embedder: Callable[[list[str]], list[list[float]]],
    report_path: str,
    settings: Settings | None = None,
) -> dict:
    """Importa documentos válidos e registra os inválidos, de forma segura."""
    settings = settings or get_settings()
    seed_contexts(session_factory, settings)
    report: dict = {"imported": 0, "skipped": 0, "items": []}

    for record in _read_chroma(chroma_dir):
        metadata = record["metadata"]
        source_id = str(metadata.get("id") or record["chroma_id"])
        with session_factory() as db:
            existing = db.get(MigrationRecord, source_id)
            if existing is not None:
                continue

            reason = _validate(record)
            if reason is not None:
                db.add(
                    MigrationRecord(
                        source_id=source_id,
                        status="skipped",
                        reason=reason,
                    )
                )
                db.commit()
                report["skipped"] += 1
                report["items"].append(
                    {"source_id": source_id, "status": "skipped", "reason": reason}
                )
                continue

            try:
                context = db.query(Context).filter_by(
                    slug=settings.default_context_id
                ).first()
                if context is None:
                    raise RuntimeError("contexto padrão não encontrado")

                original_filename: str | None = None
                storage_path: str | None = None
                file_path = metadata.get("file_path")
                if file_path:
                    path = Path(str(file_path))
                    storage_path, original_filename = save_upload(
                        path.name, path.read_bytes(), settings
                    )

                document = Document(
                    id=uuid.uuid4(),
                    context_id=context.id,
                    title=str(metadata.get("title") or "Sem título"),
                    tags=_legacy_tags(metadata.get("tags")),
                    source_type="file" if storage_path else "text",
                    original_filename=original_filename,
                    storage_path=storage_path,
                    extracted_text=str(record["content"]),
                )
                db.add(document)
                db.flush()
                repository = VectorRepository(db, embedder=embedder, settings=settings)
                repository.add_chunks(
                    document,
                    make_chunks(
                        ExtractedText(text=str(record["content"]), pages=None),
                        context.chunk_size,
                        context.chunk_overlap,
                    ),
                )
                db.add(
                    MigrationRecord(
                        source_id=source_id,
                        target_document_id=document.id,
                        status="imported",
                    )
                )
                db.commit()
                report["imported"] += 1
                report["items"].append(
                    {
                        "source_id": source_id,
                        "status": "imported",
                        "target_document_id": str(document.id),
                    }
                )
            except Exception as exc:  # falha isolada não aborta a migração
                db.rollback()
                reason = f"{type(exc).__name__}: {exc}"[:500]
                db.add(MigrationRecord(source_id=source_id, status="skipped", reason=reason))
                db.commit()
                report["skipped"] += 1
                report["items"].append(
                    {"source_id": source_id, "status": "skipped", "reason": reason}
                )

    Path(report_path).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def main() -> None:
    """Entry point CLI com dependências reais."""
    from app.infra.db import SessionLocal
    from app.infra.vector_repo import default_embedder

    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chroma-dir", default="db_docs")
    parser.add_argument("--report", default=settings.migration_report_path)
    args = parser.parse_args()

    report = migrate(
        args.chroma_dir,
        lambda: SessionLocal(),
        default_embedder,
        args.report,
        settings,
    )
    print(
        f"Migração concluída: {report['imported']} importados, "
        f"{report['skipped']} ignorados. Relatório: {args.report}"
    )


if __name__ == "__main__":
    main()
