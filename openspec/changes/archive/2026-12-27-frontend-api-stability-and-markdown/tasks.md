# Tasks

## 1. Contrato SSE e formatação Markdown

- [x] 1.1 Alterar `app/routers/chat.py` para emitir cada token como string JSON no evento `data:` de `/chat/ask-stream-sse` e declarar `text/markdown; charset=utf-8` em `/chat/ask-stream`, preservando o corpo e o histórico inalterados.
- [x] 1.2 Atualizar `ApiClient.ask_stream` em `frontend/api_client.py` para decodificar o JSON de cada evento `data:` com `json.loads`, preservando `\n`, `\r`, espaços e Unicode, e adicionar teste em `frontend/tests/test_api_client.py` com token multilinha contendo Markdown, aspas e acentos; validar com `./venv/bin/pytest frontend/tests/test_api_client.py -q`.
- [x] 1.3 Incluir diretriz de formatação Markdown e `title`/`source_page` dos trechos em `build_prompt` (`app/services/llm.py`), introduzir `PROMPT_VERSION` na chave de cache de `ChatService` (`app/services/chat.py`) e adicionar testes em `tests/test_chat.py` cobrindo prompt com metadados, token com `\n\n` preservado até o cliente SSE e invalidação de cache por versão do prompt; validar com `./venv/bin/pytest tests/test_chat.py -q`.

## 2. Estabilização e UX do chat

- [x] 2.1 Alterar `frontend/pages/chat.py` para remover `"▌"` do conteúdo Markdown, exibir indicador de progresso separado, sincronizar o histórico ao final (`st.rerun()`), normalizar `session_id`/`user_id` com `.strip() or padrão` e remover o estado morto `chat_mensagens`; atualizar `frontend/tests/fakes.py` e `frontend/tests/test_chat.py` com resposta Markdown multilinha verificando paridade entre streaming e histórico e ausência do cursor; validar com `./venv/bin/pytest frontend/tests/test_chat.py -q`.

## 3. Alinhamento de contextos e documentos com a API

- [x] 3.1 Alterar `frontend/pages/contexts.py` para enviar `"model": edit_model.strip() or None` na edição e normalizar `name`/`system_prompt`, e adicionar teste em `frontend/tests/test_contexts.py` confirmando que campo de modelo vazio não envia string vazia; validar com `./venv/bin/pytest frontend/tests/test_contexts.py -q`.
- [x] 3.2 Alterar `frontend/pages/documents.py` para avisar quando "Enviar arquivo" for acionado sem arquivo, manter estado explícito de busca que é limpo ao trocar contexto/consulta/tags, e consultar `list_docs`/`count` somente sob demanda em vez de a cada rerun; adicionar testes em `frontend/tests/test_documents.py` para esses três comportamentos; validar com `./venv/bin/pytest frontend/tests/test_documents.py -q`.

## 4. Documentação e validação integrada

- [x] 4.1 Atualizar `README.md` para documentar o formato JSON do evento SSE, o tipo `text/markdown` de `/chat/ask-stream` e a recomendação `API_TIMEOUT_S > OLLAMA_TIMEOUT_S`; verificar que o texto corresponde ao contrato implementado.
- [x] 4.2 Executar `./venv/bin/pytest -q` (backend e `frontend/tests`) e validar manualmente no Streamlit uma resposta com título, lista, negrito e bloco de código, confirmando que o Markdown renderizado durante o streaming é idêntico ao do histórico após recarregar a página.
