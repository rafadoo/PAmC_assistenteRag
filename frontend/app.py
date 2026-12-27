"""Aplicação Streamlit: shell, autenticação e navegação."""

from __future__ import annotations

import streamlit as st  # noqa: F401  (uso normal da aplicação)

# As importações também são feitas dentro de `render_shell` porque o AppTest
# executa o corpo da função isoladamente, sem o escopo global do módulo.


def render_shell() -> None:
    """Desenha a interface e despacha a área selecionada."""
    import sys
    import time
    from pathlib import Path

    import streamlit as st

    # O runner do Streamlit executa este arquivo com `frontend/` na raiz de
    # importação. Inserir a raiz do repositório permite importar o pacote
    # `frontend` sem exigir PYTHONPATH. O fallback cobre o AppTest.from_function,
    # que executa o corpo da função a partir de um arquivo temporário.
    root = Path(__file__).resolve().parents[1]
    if not (root / "frontend").exists():
        root = Path.cwd()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from frontend import api_client
    from frontend.components.token_storage import read_or_write_token
    from frontend.pages import chat, contexts, documents

    areas = ("Chat", "Documentos", "Contextos")
    st.set_page_config(page_title="Assistentes Multi-Contexto", layout="wide")

    def save_token() -> None:
        st.session_state["api_token"] = st.session_state["token_input"].strip()

    defaults = {
        "api_token": "",
        "token_input": "",
        "context_slug": "erp",
        "session_id": "sessao-streamlit",
        "user_id": "WEB01",
        "area_radio": "Chat",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)

    restored = read_or_write_token(st.session_state["api_token"])
    if restored and restored != st.session_state["api_token"]:
        st.session_state["api_token"] = restored
        st.session_state["token_input"] = restored
        st.rerun()

    if st.session_state.pop("clear_token_input", False):
        st.session_state["token_input"] = ""

    with st.sidebar:
        st.title("Assistentes")
        agora = time.time()
        if (
            "health_info" not in st.session_state
            or agora - st.session_state.get("health_checked", 0) > 30
        ):
            try:
                st.session_state["health_info"] = api_client.ApiClient().health()
            except api_client.ApiError:
                st.session_state["health_info"] = None
            st.session_state["health_checked"] = agora

        info = st.session_state.get("health_info")
        if info and info.get("status") == "ok":
            st.caption("🟢 API disponível")
            st.caption(
                f"Modelo: {info.get('default_model', '—')} · "
                f"Contexto: {info.get('default_context', '—')}"
            )
        else:
            st.caption("🔴 API indisponível")

        st.text_input(
            "Token da API",
            type="password",
            key="token_input",
            on_change=save_token,
            help="Informe o token Bearer configurado no backend.",
        )
        st.caption(f"API: {api_client.get_api_base_url()}")
        area = st.radio(
            "Área",
            areas,
            key="area_radio",
            help="Escolha entre conversa, base de conhecimento e assistentes.",
        )

    if not st.session_state["api_token"]:
        st.info("Informe o token da API na barra lateral para começar.")
        return

    client = api_client.ApiClient(token=st.session_state["api_token"])
    try:
        if area == "Chat":
            chat.render(client)
        elif area == "Documentos":
            documents.render(client)
        else:
            contexts.render(client)
    except api_client.ApiError as exc:
        if exc.status_code == 401:
            st.session_state["api_token"] = ""
            st.session_state["clear_token_input"] = True
            st.warning("Sessão expirada. Informe o token novamente.")
            return
        st.error(exc.detail)


if __name__ == "__main__":
    render_shell()
