# Proposal

## Why

Uma auditoria do frontend Streamlit e da interação com a API identificou uma falha crítica de transporte e diversos problemas de estabilidade e experiência do usuário. O endpoint `/chat/ask-stream-sse` emite `data: {token}\n\n` pressupondo que tokens nunca contêm quebras de linha; quando o Ollama envia um token como `"## Resumo\n\n- item"`, o cliente (`frontend/api_client.py`) descarta as linhas sem prefixo `data:`, perdendo conteúdo e destruindo o Markdown exibido. Somam-se a isso o cursor `▌` injetado dentro do texto Markdown, a ausência de diretriz de formatação no prompt, o envio de `model=""` na edição de contextos, estados de busca/upload inconsistentes e chamadas redundantes à API a cada rerun do Streamlit.

## What Changes

- Codificar cada token do SSE como JSON string em `data:` e decodificar no cliente, preservando integralmente `\n`, `\r`, espaços e Unicode; declarar `/chat/ask-stream` como `text/markdown; charset=utf-8`.
- Incluir diretriz de formatação Markdown e metadados de origem (`title`, `source_page`) no prompt, com versionamento da chave de cache para não servir respostas antigas sem formatação.
- Renderizar a resposta com `st.markdown` sem cursor dentro do conteúdo (indicador de progresso separado) e sincronizar o histórico ao concluir o streaming.
- Corrigir a edição de contexto para enviar `model: None` quando o campo estiver vazio, em vez de string vazia, e normalizar nome/prompt.
- Corrigir validação e estados da página de documentos: aviso ao enviar arquivo sem seleção, estado explícito de busca (sem depender da chave do botão), sanitização de `session_id`/`user_id` e remoção de estado morto no chat.
- Evitar chamadas redundantes de listagem/contagem/histórico em reruns e abas inativas do Streamlit, mantendo a API responsiva.
- Ampliar testes de regressão de contrato SSE, renderização Markdown e interações corrigidas (backend + `frontend/tests`).

## Capabilities

### New Capabilities

- `markdown-response-formatting`: contrato de formatação Markdown da resposta e preservação integral dos tokens do modelo até a renderização no frontend.

### Modified Capabilities

- `chat-sessions`: contrato do evento SSE e da chave de cache de respostas.
- `web-chat`: renderização de streaming/histórico, sincronização pós-resposta e identificação da conversa.
- `web-contexts`: edição do campo `model` e normalização de valores enviados à API.
- `web-documents`: validação de upload, estado de busca e chamadas de listagem/contagem.

## Impact

- Backend: `app/routers/chat.py`, `app/services/llm.py`, `app/services/chat.py`.
- Frontend: `frontend/api_client.py`, `frontend/pages/chat.py`, `frontend/pages/contexts.py`, `frontend/pages/documents.py`, `frontend/ui_common.py`, `frontend/tests/`.
- Contrato HTTP: o formato do payload `data:` em `/chat/ask-stream-sse` passa a ser JSON string (mudança **BREAKING** para clientes externos que consumam SSE diretamente; o frontend é atualizado junto). `/chat/ask` e `/chat/ask-stream` mantêm o corpo textual.
- Cache de respostas: a chave passa a incluir versão do prompt, invalidando respostas em cache geradas sem a nova formatação.
- Testes a executar: `./venv/bin/pytest -q` (backend e `frontend/tests`), além de validação manual do streaming Markdown no Streamlit.
