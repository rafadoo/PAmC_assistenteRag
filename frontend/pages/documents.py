"""Página de gestão da base de conhecimento."""

from __future__ import annotations


def render(client) -> None:
    import streamlit as st

    from frontend.ui_common import context_selector, parse_tags

    file_types = ["txt", "docx", "doc", "pdf", "mp3", "wav", "m4a"]
    st.header("Base de conhecimento")
    context = context_selector(client)
    tab_upload, tab_list, tab_search = st.tabs(["Enviar", "Listar", "Buscar"])

    with tab_upload:
        st.subheader("Documento textual")
        title = st.text_input("Título", key="doc_text_title")
        content = st.text_area("Conteúdo", key="doc_text_content")
        tags = st.text_input(
            "Tags (separadas por vírgula)", key="doc_text_tags"
        )
        if st.button("Enviar texto", key="doc_text_send"):
            if not title.strip() or not content.strip():
                st.warning("Informe título e conteúdo.")
            else:
                with st.spinner("Indexando documento..."):
                    result = client.upload_text(
                        {
                            "title": title,
                            "content": content,
                            "tags": parse_tags(tags),
                            "context_id": context,
                        }
                    )
                st.session_state["docs_deve_atualizar"] = True
                st.toast(f"Documento `{result['doc_id']}` criado.")
                st.success(f"Documento `{result['doc_id']}` criado no contexto {context}.")

        st.subheader("Arquivo")
        uploaded = st.file_uploader(
            "Arquivo", type=file_types, key="doc_file",
            help="Formatos aceitos: txt, docx, doc, pdf, mp3, wav e m4a.",
        )
        file_title = st.text_input("Título do arquivo", key="doc_file_title")
        file_tags = st.text_input("Tags do arquivo", key="doc_file_tags")
        if st.button("Enviar arquivo", key="doc_file_send"):
            if uploaded is None:
                st.warning("Selecione um arquivo antes de enviar.")
            else:
                with st.spinner("Extraindo e indexando arquivo..."):
                    result = client.upload_file(
                        uploaded.name,
                        uploaded.getvalue(),
                        file_title or uploaded.name,
                        parse_tags(file_tags),
                        context,
                    )
                st.session_state["docs_deve_atualizar"] = True
                st.toast(f"Arquivo indexado: {result['doc_id']}.")
                st.success(f"Arquivo `{uploaded.name}` indexado como `{result['doc_id']}`.")

    with tab_list:
        page = int(st.number_input("Página", min_value=1, value=1, key="docs_page"))
        filter_tags = st.text_input("Filtrar por tags", key="docs_filter")
        if st.button("Atualizar listagem", key="docs_refresh"):
            st.session_state["docs_deve_atualizar"] = True
        tags_filter = parse_tags(filter_tags)
        criterios = (context, page, tuple(tags_filter))
        if (
            st.session_state.get("docs_criterios") != criterios
            or st.session_state.get("docs_deve_atualizar")
        ):
            with st.spinner("Carregando documentos..."):
                st.session_state["docs_listing"] = client.list_docs(
                    context, page, 10, tags_filter
                )
                st.session_state["docs_counts"] = client.count(context, tags_filter)
            st.session_state["docs_criterios"] = criterios
            st.session_state["docs_deve_atualizar"] = False
        listing = st.session_state["docs_listing"]
        counts = st.session_state["docs_counts"]
        st.metric("Documentos no contexto", counts.get("total_docs", listing.get("total", 0)))
        st.caption(f"Contagem por tag: {counts.get('count_by_tag', {})}")

        documents = listing.get("items", [])
        if not documents:
            st.info("Nenhum documento encontrado para os filtros informados.")
        else:
            linhas = [
                {
                    "ID": str(item["doc_id"])[:8],
                    "Título": item["title"],
                    "Tags": ", ".join(item.get("tags", [])) or "—",
                    "Arquivo": "sim" if item.get("is_file") else "não",
                    "Contexto": item.get("context_id", context),
                }
                for item in documents
            ]
            st.dataframe(linhas, width="stretch", hide_index=True)

        for document in documents:
            doc_id = str(document["doc_id"])
            with st.expander(f"Editar {document['title']} ({doc_id[:8]})"):
                st.session_state.setdefault(f"title_{doc_id}", document["title"])
                st.session_state.setdefault(
                    f"tags_{doc_id}", ", ".join(document.get("tags", []))
                )
                new_title = st.text_input("Novo título", key=f"title_{doc_id}")
                new_tags = st.text_input("Novas tags", key=f"tags_{doc_id}")
                if st.button("Salvar alterações", key=f"save_{doc_id}"):
                    with st.spinner("Salvando..."):
                        client.update_doc(
                            doc_id,
                            {"title": new_title, "tags": parse_tags(new_tags)},
                            context,
                        )
                    st.session_state["docs_deve_atualizar"] = True
                    st.toast("Documento atualizado.")
                    st.success("Documento atualizado.")

                confirm_key = f"confirm_delete_{doc_id}"
                if st.button("Remover documento", key=f"delete_{doc_id}"):
                    st.session_state[confirm_key] = True
                if st.session_state.get(confirm_key):
                    st.warning(f"Confirme a remoção de **{document['title']}**.")
                    if st.button("Confirmar remoção", key=f"confirm_yes_{doc_id}"):
                        with st.spinner("Removendo..."):
                            client.delete_doc(doc_id, context)
                        st.session_state[confirm_key] = False
                        st.session_state["docs_deve_atualizar"] = True
                        st.toast("Documento removido.")
                        st.success("Documento removido.")
                    if st.button("Cancelar", key=f"confirm_no_{doc_id}"):
                        st.session_state[confirm_key] = False

                if document.get("is_file"):
                    dados_key = f"download_data_{doc_id}"
                    if st.button("Preparar download", key=f"prepare_{doc_id}"):
                        with st.spinner("Preparando arquivo..."):
                            st.session_state[dados_key] = client.download(doc_id, context)
                    if dados_key in st.session_state:
                        content, filename = st.session_state[dados_key]
                        st.download_button(
                            "Baixar arquivo",
                            data=content,
                            file_name=filename,
                            key=f"download_{doc_id}",
                        )

    with tab_search:
        query = st.text_input("Consulta", key="search_query")
        k = int(st.slider("Quantidade de resultados", 1, 10, 3, key="search_k"))
        search_tags = st.text_input("Tags da busca", key="search_tags")
        filtro_busca = (context, query.strip(), tuple(parse_tags(search_tags)))
        if st.session_state.get("search_filtro") != filtro_busca:
            st.session_state["search_filtro"] = filtro_busca
            st.session_state["busca_executada"] = False
            st.session_state["search_results"] = []
        if st.button("Buscar", key="search_go"):
            with st.spinner("Buscando..."):
                st.session_state["search_results"] = client.search(
                    query.strip(), context, k, parse_tags(search_tags)
                )
                st.session_state["busca_executada"] = True
        results = st.session_state.get("search_results", [])
        if st.session_state.get("busca_executada") and not results:
            st.info("Nenhum resultado para a busca informada.")
        for result in results:
            st.subheader(result["title"])
            st.caption(f"Score: {float(result['score']):.4f}")
            st.write(result["snippet"])
