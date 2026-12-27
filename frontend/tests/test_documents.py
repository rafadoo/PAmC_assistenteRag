"""Testes da página de documentos."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from frontend.api_client import ApiError
from frontend.pages import documents
from frontend.tests.fakes import FakeApiClient


def _run(fake: FakeApiClient) -> AppTest:
    return AppTest.from_function(documents.render, args=(fake,)).run()


def _field(at: AppTest, label: str, collection: str = "text_input"):
    return next(item for item in getattr(at, collection) if item.label == label)


def test_text_upload_returns_id():
    fake = FakeApiClient()
    at = _run(fake)
    _field(at, "Título").set_value("Cadastro")
    _field(at, "Conteúdo", "text_area").set_value("Como cadastrar cliente")
    _field(at, "Tags (separadas por vírgula)").set_value(" cliente,ERP ")
    next(b for b in at.button if b.label == "Enviar texto").click().run()

    chamadas = [payload for method, payload in fake.calls if method == "upload_text"]
    assert chamadas[-1]["tags"] == ["cliente", "ERP"]
    assert any("doc-novo" in item.value for item in at.success)


def test_upload_error_is_displayed_by_shell(monkeypatch):
    from frontend.app import render_shell

    fake = FakeApiClient()
    fake.errors["upload_text"] = ApiError(400, "Formato de arquivo não suportado")
    monkeypatch.setattr("frontend.api_client.ApiClient", lambda **_: fake)

    at = AppTest.from_function(render_shell)
    at.session_state["api_token"] = "token"
    at.run()
    at.radio[0].set_value("Documentos").run()
    _field(at, "Título").set_value("Cadastro")
    _field(at, "Conteúdo", "text_area").set_value("Conteúdo")
    next(b for b in at.button if b.label == "Enviar texto").click().run()

    assert any("Formato de arquivo não suportado" in item.value for item in at.error)


def test_pagination_and_tag_filter():
    fake = FakeApiClient()
    at = _run(fake)
    at.number_input[0].set_value(2).run()
    _field(at, "Filtrar por tags").set_value("cliente").run()

    listagens = [payload for method, payload in fake.calls if method == "list_docs"]
    contagens = [payload for method, payload in fake.calls if method == "count"]
    assert listagens[-1]["page"] == 2
    assert listagens[-1]["tags"] == ["cliente"]
    assert contagens[-1]["tags"] == ["cliente"]
    assert at.dataframe, "a listagem deve ser exibida em tabela"


def test_edit_confirmation_and_download():
    fake = FakeApiClient()
    at = _run(fake)

    titulo = next(campo for campo in at.text_input if campo.key == "title_doc-1")
    titulo.set_value("Novo título")
    tags = next(campo for campo in at.text_input if campo.key == "tags_doc-1")
    tags.set_value("specs")
    next(b for b in at.button if b.key == "save_doc-1").click().run()

    edicoes = [payload for method, payload in fake.calls if method == "update_doc"]
    assert edicoes[-1]["payload"] == {"title": "Novo título", "tags": ["specs"]}
    next(b for b in at.button if b.key == "prepare_doc-1").click().run()
    assert any(b.key == "download_doc-1" for b in at.download_button)
    assert any(method == "download" for method, _ in fake.calls)

    next(b for b in at.button if b.key == "delete_doc-1").click().run()
    assert any("Confirme a remoção" in item.value for item in at.warning)
    assert any(item["doc_id"] == "doc-1" for item in fake.docs)

    next(b for b in at.button if b.key == "confirm_no_doc-1").click().run()
    assert any(item["doc_id"] == "doc-1" for item in fake.docs)

    next(b for b in at.button if b.key == "delete_doc-1").click().run()
    next(b for b in at.button if b.key == "confirm_yes_doc-1").click().run()
    assert all(item["doc_id"] != "doc-1" for item in fake.docs)


def test_search_results_and_empty_state():
    fake = FakeApiClient()
    fake.search_results = [
        {
            "doc_id": "doc-1",
            "title": "Cadastro",
            "score": 0.91,
            "snippet": "Trecho relevante",
        }
    ]
    at = _run(fake)
    _field(at, "Consulta").set_value("cliente")
    next(b for b in at.button if b.label == "Buscar").click().run()

    buscas = [payload for method, payload in fake.calls if method == "search"]
    assert buscas[-1]["query"] == "cliente"
    assert buscas[-1]["context_id"] == "erp"
    assert any("0.9100" in item.value for item in at.caption)
    assert any("Trecho relevante" in item.value for item in at.markdown)

    fake.search_results = []
    next(b for b in at.button if b.label == "Buscar").click().run()
    assert any("Nenhum resultado" in item.value for item in at.info)


def test_file_upload_without_selection_warns():
    fake = FakeApiClient()
    at = _run(fake)
    next(b for b in at.button if b.label == "Enviar arquivo").click().run()

    assert any("Selecione um arquivo" in item.value for item in at.warning)
    assert not any(method == "upload_file" for method, _ in fake.calls)


def test_search_state_clears_on_criteria_change():
    fake = FakeApiClient()
    fake.search_results = [
        {"doc_id": "doc-1", "title": "Cadastro", "score": 0.91, "snippet": "Trecho"}
    ]
    at = _run(fake)
    _field(at, "Consulta").set_value("cliente")
    next(b for b in at.button if b.label == "Buscar").click().run()
    assert any("0.9100" in item.value for item in at.caption)

    _field(at, "Consulta").set_value("outro termo").run()
    assert not any("0.9100" in item.value for item in at.caption)
    assert not any("Nenhum resultado" in item.value for item in at.info)

    _field(at, "Consulta").set_value("cliente").run()
    next(b for b in at.button if b.label == "Buscar").click().run()
    assert any("0.9100" in item.value for item in at.caption)

    _field(at, "Tags da busca").set_value("especifico").run()
    assert not any("0.9100" in item.value for item in at.caption)

    next(b for b in at.button if b.label == "Buscar").click().run()
    assert any("0.9100" in item.value for item in at.caption)
    next(s for s in at.selectbox if s.key == "context_selector").set_value("specs-sdd").run()
    assert not any("0.9100" in item.value for item in at.caption)


def test_list_and_count_are_fetched_only_on_demand():
    fake = FakeApiClient()
    at = _run(fake)
    listagens = [payload for method, payload in fake.calls if method == "list_docs"]
    contagens = [payload for method, payload in fake.calls if method == "count"]
    assert len(listagens) == 1
    assert len(contagens) == 1

    next(b for b in at.button if b.label == "Buscar").click().run()
    listagens = [payload for method, payload in fake.calls if method == "list_docs"]
    contagens = [payload for method, payload in fake.calls if method == "count"]
    assert len(listagens) == 1
    assert len(contagens) == 1

    at.number_input[0].set_value(2).run()
    listagens = [payload for method, payload in fake.calls if method == "list_docs"]
    contagens = [payload for method, payload in fake.calls if method == "count"]
    assert len(listagens) == 2
    assert len(contagens) == 2
    assert listagens[-1]["page"] == 2

    next(b for b in at.button if b.label == "Atualizar listagem").click().run()
    listagens = [payload for method, payload in fake.calls if method == "list_docs"]
    contagens = [payload for method, payload in fake.calls if method == "count"]
    assert len(listagens) == 3
    assert len(contagens) == 3
