"""Testes da página de chat."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from frontend.api_client import ApiError
from frontend.pages import chat
from frontend.tests.fakes import FakeApiClient


def _run(fake: FakeApiClient) -> AppTest:
    return AppTest.from_function(chat.render, args=(fake,)).run()


def test_context_selector_defaults_to_erp():
    fake = FakeApiClient()
    at = _run(fake)
    assert not at.exception
    seletor = at.selectbox[0]
    assert seletor.value == "erp"
    assert set(seletor.options) == {"erp", "specs-sdd"}
    assert ("history", {"session_id": "sessao-streamlit", "context_id": "erp"}) in fake.calls


def test_streaming_markdown_matches_history_without_cursor():
    fake = FakeApiClient()
    at = _run(fake)
    at.chat_input[0].set_value("Como cadastrar cliente?").run()

    envios = [payload for method, payload in fake.calls if method == "ask_stream"]
    assert len(envios) == 1
    assert envios[0]["context_id"] == "erp"
    assert envios[0]["question"] == "Como cadastrar cliente?"

    esperado = "".join(fake.ask_tokens)
    assert "\n\n" in esperado
    assert "```python" in esperado
    assert any(item.value.strip() == esperado.strip() for item in at.markdown)
    assert not any("▌" in item.value for item in at.markdown)
    assert fake.answers[("sessao-streamlit", "erp")] == esperado
    assert "chat_mensagens" not in at.session_state


def test_blank_identifiers_use_defaults():
    fake = FakeApiClient()
    at = _run(fake)
    at.session_state["chat_session"] = "   "
    at.session_state["chat_user"] = "  "
    at.chat_input[0].set_value("Pergunta").run()

    envios = [payload for method, payload in fake.calls if method == "ask_stream"]
    assert envios[-1]["session_id"] == "sessao-streamlit"
    assert envios[-1]["user_id"] == "WEB01"
    historicos = [payload for method, payload in fake.calls if method == "history"]
    assert historicos[-1]["session_id"] == "sessao-streamlit"


def test_new_conversation_uses_new_session():
    fake = FakeApiClient()
    at = _run(fake)
    sessao_antiga = at.session_state["chat_session"]
    next(b for b in at.button if b.label == "Nova conversa").click().run()

    assert at.session_state["chat_session"] != sessao_antiga
    historicos = [payload for method, payload in fake.calls if method == "history"]
    assert historicos[-1]["session_id"] == at.session_state["chat_session"]


def test_streaming_error_is_readable():
    fake = FakeApiClient()
    fake.errors["ask_stream"] = ApiError(502, "Falha na API (502): erro interno")
    at = _run(fake)
    at.chat_input[0].set_value("Pergunta").run()

    assert any("Falha na API" in item.value for item in at.error)
    assert not any("Traceback" in item.value for item in at.error)
    assert at.chat_input, "campo de pergunta deve permanecer disponível"


def test_history_is_scoped_to_selected_context():
    fake = FakeApiClient()
    at = _run(fake)
    at.selectbox[0].set_value("specs-sdd").run()

    historicos = [payload for method, payload in fake.calls if method == "history"]
    assert historicos[-1]["context_id"] == "specs-sdd"
    assert any("mensagem de specs-sdd" in item.value for item in at.markdown)


def test_full_history_is_displayed_without_twenty_message_limit():
    class LongHistoryClient(FakeApiClient):
        def history(self, session_id, context_id=None):
            super().history(session_id, context_id)
            mensagens = [
                {"role": "user" if i % 2 == 0 else "assistant", "text": f"mensagem-{i:02d}"}
                for i in range(25)
            ]
            return {
                "session_id": session_id,
                "context_id": context_id or "erp",
                "messages": mensagens,
            }

    at = _run(LongHistoryClient())
    assert not at.exception
    textos = [item.value for item in at.markdown]
    assert "mensagem-00" in textos
    assert "mensagem-24" in textos
    assert len([t for t in textos if t.startswith("mensagem-")]) == 25


def test_partial_stream_error_clears_fragment():
    class PartialErrorClient(FakeApiClient):
        def ask_stream(self, payload):
            self.calls.append(("ask_stream", payload))
            yield "fragmento-incompleto-"
            raise ApiError(502, "Resposta incompleta do modelo")

    at = _run(PartialErrorClient())
    at.chat_input[0].set_value("Pergunta").run()

    assert any("Resposta incompleta do modelo" in item.value for item in at.error)
    assert not any("fragmento-incompleto-" in item.value for item in at.markdown)

