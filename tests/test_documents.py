"""Testes de upload, chunking, busca, tags, arquivos e limpeza."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select

from app.errors import AppError
from app.infra.models import Document, DocumentChunk
from tests.conftest import _auth


def test_upload_crud_tags_and_count(client_with_fakes):
    response = client_with_fakes.post(
        "/docs/upload",
        json={
            "title": "Cadastro",
            "content": "Para cadastrar um cliente acesse Cadastros e clique em Novo.",
            "tags": [" cliente ", "cliente", "cadastro"],
        },
        headers=_auth(),
    )
    assert response.status_code == 201
    doc_id = response.json()["doc_id"]
    assert response.json()["tags"] == ["cliente", "cadastro"]

    listing = client_with_fakes.get("/docs/list", headers=_auth()).json()
    assert listing["total"] == 1
    assert listing["items"][0]["doc_id"] == doc_id

    search = client_with_fakes.get(
        "/docs/search", params={"query": "cadastrar cliente"}, headers=_auth()
    ).json()
    assert search[0]["doc_id"] == doc_id
    assert 0 <= search[0]["score"] <= 1

    client_with_fakes.post(
        "/docs/upload",
        json={"title": "Outro", "content": "Texto sobre cliente.", "tags": ["cliente"]},
        headers=_auth(),
    )
    count = client_with_fakes.get("/docs/count", headers=_auth()).json()
    assert count == {
        "total_docs": 2,
        "count_by_tag": {"cliente": 2, "cadastro": 1},
        "context_id": "erp",
    }

    response = client_with_fakes.put(
        f"/docs/update/{doc_id}",
        json={"title": "Novo título", "tags": ["specs"]},
        headers=_auth(),
    )
    assert response.status_code == 200
    assert response.json()["tags"] == ["specs"]
    filtered = client_with_fakes.get(
        "/docs/list", params={"tags": ["specs"]}, headers=_auth()
    ).json()
    assert filtered["total"] == 1

    response = client_with_fakes.delete(f"/docs/{doc_id}", headers=_auth())
    assert response.status_code == 204
    assert client_with_fakes.delete(f"/docs/{doc_id}", headers=_auth()).status_code == 204


def test_chunking_with_overlap(client_with_fakes, db_session):
    text = ("Contexto sobre cliente e cadastro. " * 120).strip()
    response = client_with_fakes.post(
        "/docs/upload",
        json={"title": "Longo", "content": text, "tags": ["cliente"]},
        headers=_auth(),
    )
    assert response.status_code == 201

    chunks = list(
        db_session.scalars(select(DocumentChunk).order_by(DocumentChunk.chunk_index))
    )
    assert len(chunks) > 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].metadata_["title"] == "Longo"
    assert chunks[0].metadata_["tags"] == ["cliente"]
    first_words = chunks[0].content.split()[-12:]
    assert any(word in chunks[1].content for word in first_words)


def test_search_is_scoped_by_context_and_tags(client_with_fakes):
    for slug in ("erp", "specs-sdd"):
        response = client_with_fakes.post(
            "/docs/upload",
            json={
                "title": f"doc-{slug}",
                "content": "cliente cadastro texto exclusivo",
                "tags": ["cliente" if slug == "erp" else "specs"],
                "context_id": slug,
            },
            headers=_auth(),
        )
        assert response.status_code == 201

    erp_results = client_with_fakes.get(
        "/docs/search",
        params={"query": "cliente", "context_id": "erp"},
        headers=_auth(),
    ).json()
    specs_results = client_with_fakes.get(
        "/docs/search",
        params={"query": "cliente", "context_id": "specs-sdd"},
        headers=_auth(),
    ).json()
    assert {item["context_id"] for item in erp_results} == {"erp"}
    assert {item["context_id"] for item in specs_results} == {"specs-sdd"}
    assert {item["doc_id"] for item in erp_results}.isdisjoint(
        {item["doc_id"] for item in specs_results}
    )

    tagged = client_with_fakes.get(
        "/docs/search",
        params={"query": "cliente", "context_id": "specs-sdd", "tags": ["specs"]},
        headers=_auth(),
    ).json()
    assert {item["context_id"] for item in tagged} == {"specs-sdd"}


def test_file_upload_download_and_cleanup(client_with_fakes, tmp_path):
    response = client_with_fakes.post(
        "/docs/upload-file",
        files={"file": ("../../etc/passwd.txt", b"x", "text/plain")},
        headers=_auth(),
    )
    assert response.status_code == 400

    content = b"cliente: Maria Silva\nproduto: ERP"
    response = client_with_fakes.post(
        "/docs/upload-file",
        files={"file": ("clientes.txt", content, "text/plain")},
        data={"title": "Clientes", "tags": ["arquivo"]},
        headers=_auth(),
    )
    assert response.status_code == 201
    doc_id = response.json()["doc_id"]
    assert response.json()["filename"] == "clientes.txt"

    listing = client_with_fakes.get("/docs/list", headers=_auth()).json()
    assert listing["items"][0]["is_file"] is True
    assert listing["items"][0]["tags"] == ["arquivo"]

    download = client_with_fakes.get(f"/docs/download/{doc_id}", headers=_auth())
    assert download.status_code == 200
    assert download.content == content

    response = client_with_fakes.delete(f"/docs/file/{doc_id}", headers=_auth())
    assert response.status_code == 204
    assert client_with_fakes.get(f"/docs/download/{doc_id}", headers=_auth()).status_code == 404
    assert db_count(client_with_fakes) == 0


def db_count(client) -> int:
    """Conta documentos via endpoint (usado após remoção)."""
    return client.get("/docs/count", headers=_auth()).json()["total_docs"]


def test_audio_transcription_cleans_temp_file(client_with_fakes, monkeypatch):
    recorded: dict[str, str] = {}

    class FakeWhisper:
        def transcribe(self, path: str) -> dict:
            recorded["path"] = path
            return {"text": "reunião sobre cliente e prazos"}

    monkeypatch.setattr(
        "app.services.ingestion._load_whisper", lambda _: FakeWhisper()
    )
    response = client_with_fakes.post(
        "/docs/upload-file",
        files={"file": ("reuniao.mp3", b"fake-audio", "audio/mpeg")},
        data={"title": "Reunião", "context_id": "audio-reunioes"},
        headers=_auth(),
    )
    assert response.status_code == 201
    assert Path(recorded["path"]).exists() is False

    results = client_with_fakes.get(
        "/docs/search",
        params={"query": "reunião cliente", "context_id": "audio-reunioes"},
        headers=_auth(),
    ).json()
    assert len(results) == 1


def test_upload_multiple_returns_usable_ids(client_with_fakes):
    response = client_with_fakes.post(
        "/docs/upload-multiple",
        json={
            "documents": [
                {"title": "A", "content": "cliente um", "tags": ["cliente"]},
                {"title": "B", "content": "cliente dois", "tags": ["cliente"]},
            ]
        },
        headers=_auth(),
    )
    assert response.status_code == 201
    assert response.json()["total_docs"] == 2
    for document in response.json()["documents"]:
        doc_id = document["doc_id"]
        assert (
            client_with_fakes.get(
                "/docs/search", params={"query": "cliente"}, headers=_auth()
            ).status_code
            == 200
        )
        assert (
            client_with_fakes.delete(f"/docs/{doc_id}", headers=_auth()).status_code
            == 204
        )


def test_empty_content_is_rejected(client_with_fakes):
    response = client_with_fakes.post(
        "/docs/upload",
        json={"title": "Vazio", "content": "   ", "tags": []},
        headers=_auth(),
    )
    assert response.status_code == 422
