"""Testes da página de administração de contextos."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from frontend.app import render_shell
from frontend.pages import contexts
from frontend.tests.fakes import FakeApiClient


def _run(fake: FakeApiClient) -> AppTest:
    return AppTest.from_function(contexts.render, args=(fake,)).run()


def _field(at: AppTest, label: str, collection: str = "text_input"):
    return next(item for item in getattr(at, collection) if item.label == label)


def test_contexts_are_listed():
    fake = FakeApiClient()
    at = _run(fake)
    assert not at.exception
    assert any("**erp**" in item.value for item in at.markdown)
    assert any("**specs-sdd**" in item.value for item in at.markdown)


def test_create_and_edit_context():
    fake = FakeApiClient()
    at = _run(fake)
    _field(at, "Slug", "text_input")  # primeiro campo: criação
    at.text_input[0].set_value("juridico")
    at.text_input[1].set_value("Jurídico")
    at.text_area[0].set_value("Você é um assistente jurídico.")
    next(b for b in at.button if b.key == "ctx_create").click().run()

    criacoes = [payload for method, payload in fake.calls if method == "create_context"]
    assert criacoes[-1]["slug"] == "juridico"
    assert any(item["slug"] == "juridico" for item in fake.contexts)

    seletor = next(s for s in at.selectbox if s.key == "ctx_edit_select")
    seletor.set_value("juridico").run()
    campo_nome = next(c for c in at.text_input if c.key == "ctx_name_juridico")
    campo_nome.set_value("Jurídico SA")
    next(b for b in at.button if b.key == "ctx_save").click().run()

    edicoes = [payload for method, payload in fake.calls if method == "update_context"]
    assert edicoes[-1]["name"] == "Jurídico SA"


def test_form_validation_prevents_api_call():
    fake = FakeApiClient()
    at = _run(fake)

    next(b for b in at.button if b.key == "ctx_create").click().run()
    assert any("Informe slug, nome e prompt" in item.value for item in at.warning)
    assert not any(method == "create_context" for method, _ in fake.calls)

    _field(at, "Slug").set_value("juridico")
    next(c for c in at.text_input if c.label == "Nome").set_value("Jurídico")
    at.text_area[0].set_value("Prompt")
    chunk = next(n for n in at.number_input if n.label == "Tamanho do chunk")
    overlap = next(n for n in at.number_input if n.label == "Sobreposição")
    chunk.set_value(100).run()
    overlap.set_value(150).run()
    next(b for b in at.button if b.key == "ctx_create").click().run()

    assert any("sobreposição deve ser menor" in item.value for item in at.warning)
    assert not any(method == "create_context" for method, _ in fake.calls)


def test_duplicate_slug_error_is_displayed(monkeypatch):
    fake = FakeApiClient()
    monkeypatch.setattr("frontend.api_client.ApiClient", lambda **_: fake)

    at = AppTest.from_function(render_shell)
    at.session_state["api_token"] = "token"
    at.run()
    at.radio[0].set_value("Contextos").run()
    _field(at, "Slug").set_value("erp")
    next(c for c in at.text_input if c.label == "Nome").set_value("ERP duplicado")
    at.text_area[0].set_value("Prompt")
    next(b for b in at.button if b.key == "ctx_create").click().run()

    assert any("Slug de contexto já existente" in item.value for item in at.error)


def test_logical_removal_requires_confirmation():
    fake = FakeApiClient()
    at = _run(fake)
    seletor = next(s for s in at.selectbox if s.key == "ctx_delete_select")
    seletor.set_value("specs-sdd").run()

    next(b for b in at.button if b.key == "ctx_delete").click().run()
    assert any("Marque a confirmação" in item.value for item in at.warning)
    assert any(item["slug"] == "specs-sdd" for item in fake.contexts)

    next(c for c in at.checkbox if c.key == "ctx_delete_confirm").check().run()
    next(b for b in at.button if b.key == "ctx_delete").click().run()
    assert all(item["slug"] != "specs-sdd" for item in fake.contexts)


def test_empty_edit_model_is_sent_as_none():
    fake = FakeApiClient()
    at = _run(fake)
    next(c for c in at.text_input if c.key == "ctx_model_erp").set_value("   ").run()
    next(c for c in at.text_input if c.key == "ctx_name_erp").set_value("  ERP  ").run()
    next(b for b in at.button if b.key == "ctx_save").click().run()

    edicoes = [payload for method, payload in fake.calls if method == "update_context"]
    assert edicoes[-1]["model"] is None
    assert edicoes[-1]["name"] == "ERP"
    assert "model" in edicoes[-1]


def test_default_context_cannot_be_removed():
    fake = FakeApiClient()
    at = _run(fake)
    seletor = next(s for s in at.selectbox if s.key == "ctx_delete_select")
    seletor.set_value("erp").run()
    next(c for c in at.checkbox if c.key == "ctx_delete_confirm").check().run()
    next(b for b in at.button if b.key == "ctx_delete").click().run()
    assert any(item["slug"] == "erp" for item in fake.contexts)
    assert any("contexto padrão" in item.value.lower() for item in at.exception)
