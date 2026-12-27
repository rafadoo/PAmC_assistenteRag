# Proposal

## Why

O frontend Streamlit funciona, mas tem limitações de usabilidade. A mais grave: o parser SSE em `frontend/api_client.py` aplica `.strip()` em cada token, removendo os espaços que o Ollama envia; com `st.write_stream`, a resposta aparece colada (`Otemadolivro...`). Além disso, o chat usa campo de texto e botão em vez de `st.chat_input`, não oferece “Nova conversa”, os uploads não mostram progresso, a listagem de documentos e os contextos são apresentados de forma muito crua, e o timeout do cliente ainda é fixo em código.

## What Changes

- Preservar espaços dos tokens SSE e renderizar a resposta de forma legível, com cursor durante o streaming.
- Tornar o chat mais conversacional: `st.chat_input`, histórico em estado da interface, botão “Nova conversa” e mensagens com bolhas.
- Mostrar feedback visual em uploads (`spinner`/`toast`) e permitir configurar o timeout por `API_TIMEOUT_S`.
- Melhorar a apresentação de documentos: tabela paginada, tags em destaque, busca com score legível e confirmação de exclusão mais clara.
- Apresentar contextos em cartões com persona/modelo resumidos e formulários com validação.
- Padronizar textos, tooltips e avisos em português; exibir status da API na barra lateral.
- Nenhuma alteração no backend.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `web-chat`: streaming com espaços preservados, interface de conversa e recuperação de erros.
- `web-documents`: feedback de upload e apresentação aprimorada de listagem, busca e remoção.
- `web-app-shell`: timeout configurável, status da API e feedback visual consistente.
- `web-contexts`: apresentação em cartões e validação dos formulários.

## Impact

- Código: `frontend/api_client.py`, `frontend/app.py`, `frontend/pages/chat.py`, `frontend/pages/documents.py`, `frontend/pages/contexts.py`, `frontend/ui_common.py`.
- Testes: `frontend/tests/` com casos de espaçamento, streaming, upload e navegação.
- Documentação: `README.md` com a nova variável `API_TIMEOUT_S` e as interações do chat.
- Backend: intacto; nenhum endpoint ou schema é alterado.
