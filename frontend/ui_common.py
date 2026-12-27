"""Auxiliares visuais compartilhados entre as páginas."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import ApiClient


def parse_tags(raw: str) -> list[str]:
    """Converte uma linha de tags separadas por vírgula em lista."""
    return [item.strip() for item in (raw or "").split(",") if item.strip()]


def context_selector(client: ApiClient, label: str = "Contexto") -> str:
    """Seleciona o contexto ativo, com `erp` como padrão."""
    contexts = client.list_contexts()
    slugs = [item["slug"] for item in contexts] or ["erp"]
    current = st.session_state.get("context_slug", "erp")
    index = slugs.index(current) if current in slugs else 0
    selected = st.selectbox(label, slugs, index=index, key="context_selector")
    st.session_state["context_slug"] = selected
    return selected
