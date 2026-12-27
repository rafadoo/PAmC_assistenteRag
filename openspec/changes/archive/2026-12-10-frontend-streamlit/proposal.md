# Proposal

## Why

A API já expõe chat com RAG, streaming, documentos e contextos, mas hoje só é possível interagir por `curl` ou Swagger. Isso afasta usuários não técnicos e dificulta demonstrar o isolamento entre assistentes. Uma interface Streamlit permite usar o sistema sem alterar o backend.

## What Changes

- Criar um aplicativo Streamlit em `frontend/` com três áreas: Chat, Documentos e Contextos.
- Criar um cliente HTTP único com `Authorization: Bearer <token>` e URL configurável por `API_BASE_URL`.
- Acrescentar campo de token na interface com persistência no navegador (`localStorage`) via componente customizado do Streamlit.
- Chat com seleção de assistente, streaming SSE token a token e histórico da sessão.
- Gestão da base de conhecimento: upload textual e de arquivos, listagem paginada, busca com score, atualização, remoção, download e contagem por tag.
- Administração de contextos: listar, criar, atualizar e remover logicamente.
- Nenhuma alteração no backend: as chamadas são feitas pelo servidor Streamlit à API, sem necessidade de CORS.

## Capabilities

### New Capabilities

- `web-app-shell`: configuração da URL da API, autenticação por token e tratamento consistente de erros na aplicação Streamlit.
- `web-chat`: conversa com o assistente selecionado, streaming progressivo e consulta de histórico.
- `web-documents`: upload, listagem, busca, atualização, remoção e download de documentos pela interface.
- `web-contexts`: criação, listagem, atualização e remoção lógica de contextos pela interface.

### Modified Capabilities

Nenhuma (as specs de API existentes descrevem o backend, que permanece inalterado).

## Impact

- Código: novo diretório `frontend/` (`app.py`, `api_client.py`, `components/token_storage/`, páginas) e `frontend/requirements.txt`.
- Dependências: `streamlit` e `httpx` instaladas no mesmo venv do projeto.
- Configuração: `API_BASE_URL` (padrão `http://127.0.0.1:8000`).
- Backend: intacto; todos os endpoints necessários já existem.
- Validação: testes do cliente HTTP com `httpx.MockTransport`, smoke test com `streamlit.testing.v1.AppTest` e checklist manual da API em execução.
