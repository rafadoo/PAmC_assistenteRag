"""Página de administração de assistentes/contextos."""

from __future__ import annotations


def render(client) -> None:
    import streamlit as st

    st.header("Assistentes e contextos")
    contexts = client.list_contexts()
    if not contexts:
        st.info("Nenhum contexto disponível.")
        return

    st.subheader("Assistentes disponíveis")
    for context in contexts:
        with st.container(border=True):
            persona = context.get("system_prompt", "")
            resumo = persona[:120] + ("..." if len(persona) > 120 else "")
            st.markdown(
                f"**{context['slug']}** — {context['name']} · "
                f"modelo: `{context['model']}` · "
                f"{'ativo' if context.get('is_active') else 'inativo'}"
            )
            st.caption(resumo)

    tab_create, tab_edit, tab_delete = st.tabs(["Criar", "Editar", "Remover"])

    with tab_create:
        slug = st.text_input("Slug", key="ctx_new_slug")
        name = st.text_input("Nome", key="ctx_new_name")
        prompt = st.text_area("Prompt do sistema", key="ctx_new_prompt")
        model = st.text_input("Modelo", key="ctx_new_model")
        k = int(st.number_input("Resultados (k)", min_value=1, value=3, key="ctx_new_k"))
        chunk_size = int(
            st.number_input("Tamanho do chunk", min_value=100, value=1000, key="ctx_new_chunk")
        )
        overlap = int(
            st.number_input("Sobreposição", min_value=0, value=150, key="ctx_new_overlap")
        )
        if st.button("Criar contexto", key="ctx_create"):
            if not slug.strip() or not name.strip() or not prompt.strip():
                st.warning("Informe slug, nome e prompt do sistema.")
            elif overlap >= chunk_size:
                st.warning("A sobreposição deve ser menor que o tamanho do chunk.")
            else:
                client.create_context(
                    {
                        "slug": slug.strip(),
                        "name": name.strip(),
                        "system_prompt": prompt,
                        "model": model.strip() or None,
                        "retrieval_k": k,
                        "chunk_size": chunk_size,
                        "chunk_overlap": overlap,
                    }
                )
                st.toast(f"Contexto `{slug.strip()}` criado.")
                st.success(f"Contexto `{slug.strip()}` criado.")
                st.rerun()

    with tab_edit:
        slugs = [item["slug"] for item in contexts]
        selected = st.selectbox("Contexto", slugs, key="ctx_edit_select")
        context = next(item for item in contexts if item["slug"] == selected)
        st.session_state.setdefault(f"ctx_name_{selected}", context["name"])
        st.session_state.setdefault(
            f"ctx_prompt_{selected}", context["system_prompt"]
        )
        st.session_state.setdefault(f"ctx_model_{selected}", context.get("model") or "")
        edit_name = st.text_input("Nome", key=f"ctx_name_{selected}")
        edit_prompt = st.text_area("Prompt do sistema", key=f"ctx_prompt_{selected}")
        edit_model = st.text_input("Modelo", key=f"ctx_model_{selected}")
        if st.button("Salvar alterações", key="ctx_save"):
            if not edit_name.strip() or not edit_prompt.strip():
                st.warning("Informe nome e prompt do sistema.")
            else:
                client.update_context(
                    selected,
                    {
                        "name": edit_name.strip(),
                        "system_prompt": edit_prompt.strip(),
                        "model": (edit_model or "").strip() or None,
                    },
                )
                st.toast(f"Contexto `{selected}` atualizado.")
                st.success(f"Contexto `{selected}` atualizado.")

    with tab_delete:
        to_delete = st.selectbox("Contexto", slugs, key="ctx_delete_select")
        confirm = st.checkbox("Confirmar remoção lógica", key="ctx_delete_confirm")
        if st.button("Remover contexto", key="ctx_delete"):
            if not confirm:
                st.warning("Marque a confirmação para remover.")
            else:
                client.delete_context(to_delete)
                st.toast(f"Contexto `{to_delete}` removido.")
                st.success(f"Contexto `{to_delete}` removido.")
                st.rerun()
