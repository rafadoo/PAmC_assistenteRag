"""Página de conversa com o assistente selecionado."""

from __future__ import annotations


def render(client) -> None:
    import uuid

    import streamlit as st

    from frontend.api_client import ApiError
    from frontend.ui_common import context_selector

    st.header("Chat")
    context = context_selector(client)

    st.session_state.setdefault("chat_session", "sessao-streamlit")
    st.session_state.setdefault("chat_user", "WEB01")

    if st.button("Nova conversa", key="chat_nova"):
        st.session_state["chat_session"] = uuid.uuid4().hex[:8]

    with st.expander("Identificação da conversa", expanded=False):
        raw_session = st.text_input("Sessão", key="chat_session")
        raw_user = st.text_input("Usuário", key="chat_user")

    session_id = (raw_session or "").strip() or "sessao-streamlit"
    user_id = (raw_user or "").strip() or "WEB01"
    st.caption(f"Assistente: **{context}** · Sessão: `{session_id}`")

    historico = client.history(session_id, context)
    mensagens = historico.get("messages", [])
    if not mensagens:
        st.info("Nenhuma mensagem nesta sessão/contexto. Envie uma pergunta abaixo.")
    for mensagem in mensagens:
        with st.chat_message(mensagem["role"]):
            st.markdown(mensagem["text"])

    pergunta = st.chat_input("Pergunta", key="chat_input")
    if pergunta and pergunta.strip():
        with st.chat_message("user"):
            st.markdown(pergunta)
        payload = {
            "session_id": session_id,
            "user_id": user_id,
            "question": pergunta,
            "context_id": context,
        }
        with st.chat_message("assistant"):
            placeholder = st.empty()
            progress = st.empty()
            texto = ""
            try:
                for token in client.ask_stream(payload):
                    texto += token
                    placeholder.markdown(texto)
                    progress.caption("Gerando resposta…")
                progress.empty()
                st.rerun()
            except ApiError as exc:
                placeholder.empty()
                progress.empty()
                st.error(exc.detail)
