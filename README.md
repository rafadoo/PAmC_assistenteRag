# API de Assistentes Multi-Contexto

API FastAPI para chat e RAG com **múltiplos assistentes por contexto/domínio** (ERP, Specs SDD, Estudos, Suporte, Áudio/Reuniões). Os embeddings e metadados são persistidos em **PostgreSQL com `pgvector`**; histórico, cache e registros de documentos/arquivos também vivem no banco, sem estruturas voláteis em memória.

## Requisitos

- Python 3.12
- PostgreSQL 16 com extensão `pgvector`
- Ollama com os modelos de chat configurados e `nomic-embed-text` (dimensão 768)
- Opcional: Whisper para transcrição de áudio (carregado sob demanda)

## Instalação

```bash
./venv/bin/pip install -r requirements.txt
```

## Configuração

Defina as variáveis no `.env` (nunca versionado) ou no ambiente:

| Variável | Descrição |
| --- | --- |
| `API_TOKEN` | Token Bearer obrigatório (falha na inicialização se ausente) |
| `DATABASE_URL` | URL SQLAlchemy do PostgreSQL, ex.: `postgresql+psycopg://user:senha@host:5432/db` |
| `OLLAMA_HOST` | Endereço base do Ollama |
| `OLLAMA_MODEL` | Modelo padrão efetivo de chat: prevalece sobre o `model` salvo no contexto; `model` informado na requisição é exceção explícita |
| `EMBEDDING_MODEL` | Modelo de embeddings (padrão: `nomic-embed-text`) |
| `DEFAULT_CONTEXT_ID` | Contexto usado quando `context_id` é omitido (padrão: `erp`) |
| `DEFAULT_K` | Quantidade padrão de chunks recuperados |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | Tamanho e sobreposição dos chunks |
| `MAX_UPLOAD_MB` | Tamanho máximo de arquivo enviado |
| `OLLAMA_TIMEOUT_S` | Timeout das chamadas externas (padrão: `900` segundos) |
| `API_TIMEOUT_S` | Timeout das chamadas do frontend (padrão: `960` segundos; recomendado `> OLLAMA_TIMEOUT_S`) |
| `WHISPER_MODEL` | Modelo local do Whisper |
| `UPLOAD_DIR` | Diretório dos arquivos persistidos |
| `MIGRATION_REPORT_PATH` | Caminho do relatório da migração do Chroma |

A configuração é carregada na inicialização e mantida em cache: após alterar `.env`, **reinicie o servidor** (`uvicorn`) e confirme o modelo ativo em `GET /health` (`default_model`).

## Banco de dados

Aplique o schema antes de iniciar a API:

```bash
DATABASE_URL=<url> API_TOKEN=<token> ./venv/bin/alembic upgrade head
```

Os contextos iniciais (`erp`, `specs-sdd`, `estudos`, `suporte`, `audio-reunioes`) são inseridos de forma idempotente no startup.

## Execução

```bash
./venv/bin/python -m uvicorn apiERP:app --host 0.0.0.0 --port 8000
# ou
./venv/bin/python apiERP.py
```

Documentação interativa: `http://localhost:8000/docs`. Health check público: `GET /health` (não expõe hosts, tokens ou string de conexão).

Todas as demais rotas exigem `Authorization: Bearer <API_TOKEN>`.

## Frontend (Streamlit)

Instale as dependências do frontend no mesmo venv:

```bash
./venv/bin/pip install -r frontend/requirements.txt
```

Inicie a interface com a API já em execução:

```bash
API_BASE_URL=http://127.0.0.1:8000 ./venv/bin/streamlit run frontend/app.py --server.port 8501
```

Abra `http://localhost:8501` e informe o token na barra lateral. Não é necessário definir `PYTHONPATH` nem qualquer outra variável para importar o pacote `frontend` — o próprio script ajusta o caminho de importação. O token é reutilizado em todas as chamadas e restaurado do navegador após recarregar a página. A aplicação tem três áreas:

- **Chat**: escolha do assistente, sessão/usuário, campo de conversa, resposta com streaming progressivo, botão **Nova conversa** e histórico.
- **Documentos**: upload textual e de arquivos com indicador de processamento, listagem em tabela com paginação e tags, busca com score, edição, remoção com confirmação e download.
- **Contextos**: cartões com persona/modelo, criação e edição com validação, remoção lógica de assistentes.

### Capturas de tela

**Chat** — resposta em Markdown estruturado (títulos, listas, negrito e bloco de código):

![Tela do chat](chat.png)

**Aba Documentos** — listagem paginada, filtro por tags e contagem do contexto:

![Aba Documentos](doc.png)

`API_BASE_URL` tem como padrão `http://127.0.0.1:8000`. `API_TIMEOUT_S` define o timeout das chamadas do frontend (padrão `960` segundos); recomenda-se mantê-lo **maior que `OLLAMA_TIMEOUT_S`** (padrão `900` segundos) para não interromper respostas longas antes do modelo terminar. Se a porta 8501 estiver ocupada, use outra, por exemplo `--server.port 8502`.

**Orçamento de geração (evita respostas cortadas):** a API envia `options.num_ctx`, `options.num_predict` e `think` explicitamente ao `/api/chat` do Ollama, configuráveis por `OLLAMA_NUM_CTX` (padrão `8192`), `OLLAMA_NUM_PREDICT` (padrão `2048`) e `OLLAMA_THINK` (padrão `false`; use `true` para ativar o raciocínio do modelo, com `num_ctx` maior). O prompt RAG é limitado a `(OLLAMA_NUM_CTX - OLLAMA_NUM_PREDICT - 512) * 2,5` caracteres, preservando persona, instruções e pergunta; trechos recuperados excedentes são descartados por último. Para contextos com `retrieval_k`/`chunk_size` elevados, aumente `OLLAMA_NUM_CTX` (avaliando memória/VRAM no host do Ollama) ou reduza esses parâmetros no contexto. Gerações encerradas por `done_reason: "length"` ou sem conteúdo retornam 502 e não gravam histórico nem cache. Alterações nessas variáveis exigem reiniciar API e Streamlit juntos.

## Contextos e assistentes

Cada contexto isola persona (`system_prompt`), base documental, histórico e cache. O modelo efetivo segue a precedência `model` da requisição > `OLLAMA_MODEL` do `.env` > `model` salvo no contexto (fallback quando o ambiente não define modelo); os contextos iniciais são criados com `OLLAMA_MODEL`. Quando `context_id` não é informado, usa-se o padrão `erp`; um contexto inexistente ou inativo retorna 404 (sem fallback).

| Método | Rota | Finalidade |
| --- | --- | --- |
| `POST` | `/contexts` | Criar contexto (slug único) |
| `GET` | `/contexts` | Listar contextos ativos |
| `GET` | `/contexts/{slug}` | Consultar contexto |
| `PUT` | `/contexts/{slug}` | Atualizar persona/modelo/parâmetros |
| `DELETE` | `/contexts/{slug}` | Remoção lógica (exceto o padrão) |

## Base de conhecimento

| Método | Rota | Finalidade |
| --- | --- | --- |
| `POST` | `/docs/upload` | Documento textual com `title`, `content` e `tags` |
| `POST` | `/docs/upload-multiple` | Vários documentos em uma requisição |
| `POST` | `/docs/upload-file` | Arquivo (multipart `file`, `title`, `tags`, `context_id`) |
| `GET` | `/docs/list` | Lista paginada (`page`, `page_size`, `context_id`, `tags`) |
| `GET` | `/docs/search` | Busca por similaridade (`query`, `k`, `context_id`, `tags`) com `score` |
| `PUT` | `/docs/update/{doc_id}` | Atualizar `title` e/ou `tags` |
| `DELETE` | `/docs/{doc_id}` | Remover documento, chunks e arquivo |
| `DELETE` | `/docs/file/{doc_id}` | Alias legado da remoção |
| `GET` | `/docs/download/{doc_id}` | Download do arquivo original |
| `GET` | `/docs/count` | Total de documentos e contagem por tag |

Formatos aceitos: `.txt`, `.docx`, `.doc`, `.pdf`, `.mp3`, `.wav`, `.m4a`. A extração `.doc` usa `olefile` (e `textract` quando disponível). Arquivos são gravados com nome gerado; o nome original é apenas metadado.

Textos longos são divididos em chunks com sobreposição e metadados de documento, página, título, tags e contexto. Tags são listas normalizadas (aparadas, sem vazias nem duplicatas) em upload, listagem, busca, atualização e contagem.

## Chat

| Método | Rota | Finalidade |
| --- | --- | --- |
| `POST` | `/chat/ask` | Resposta completa com RAG e cache |
| `POST` | `/chat/ask-stream` | Streaming de Markdown (`text/markdown; charset=utf-8`) |
| `POST` | `/chat/ask-stream-sse` | Streaming SSE (`data: <json-string>\n\n`) |
| `GET` | `/chat/history/{session_id}` | Histórico persistido (`context_id` opcional) |

Corpo de `/chat/ask`:

```json
{
  "session_id": "sessao123",
  "user_id": "USR01",
  "question": "Como cadastrar um cliente?",
  "model": "llama3",
  "context_id": "erp"
}
```

O prompt combina a persona do contexto, apenas os trechos recuperados daquele contexto (com `title` e `source_page` quando disponíveis) e a diretriz de formatação em Markdown estruturado. O cache usa chave com contexto, sessão, pergunta normalizada, modelo, versão da base e versão do prompt; qualquer mudança documental ou de formatação invalida a entrada.

Em `/chat/ask-stream-sse`, cada token é emitido como string JSON no campo `data:` — por exemplo, `data: "## Resumo\\n\\n- **item**"\n\n` — para preservar integralmente quebras de linha, espaços e Unicode. Esse formato é **BREAKING** para consumidores externos que esperavam `data: <texto>`; backend e frontend devem ser implantados juntos.

## Migração do Chroma

O runtime não depende mais de Chroma. Para importar uma base legada uma única vez:

```bash
DATABASE_URL=<url> API_TOKEN=<token> ./venv/bin/python scripts/migrate_chroma_to_pg.py \
  --chroma-dir db_docs --report migration_report.json
```

Registros vazios ou com arquivo inexistente são ignorados e listados no relatório; a execução é idempotente por `source_id`. `db_docs/` e `uploaded_files/` são mantidos como backup. O procedimento de rollback está em [`ROLLBACK.md`](ROLLBACK.md).

## Testes

```bash
./venv/bin/python -m pytest -q
```

Os testes usam PostgreSQL/pgvector real e **nunca** herdam `DATABASE_URL` do ambiente: o `tests/conftest.py` lê `TEST_DATABASE_URL` e sobrescreve `DATABASE_URL` no processo de teste antes de importar a aplicação. Sem `TEST_DATABASE_URL`, o padrão é `postgresql+psycopg://test@127.0.0.1:55432/fastapi_chat_test`. Para subir esse banco de teste local:

```bash
docker run -d --name fastapi-chat-test-db \
  -e POSTGRES_USER=test -e POSTGRES_HOST_AUTH_METHOD=trust \
  -e POSTGRES_DB=fastapi_chat_test -p 55432:5432 pgvector/pgvector:pg16
```

Para usar outro banco, defina `TEST_DATABASE_URL` (não `DATABASE_URL`). Antes de qualquer `drop_all()`/`create_all()`, um guard confirma que o alvo tem host local (`127.0.0.1` ou `localhost`) **e** porta `55432` **ou** nome terminado em `_test`; caso contrário a execução é abortada sem DDL e sem expor credenciais na mensagem. Integrações externas (Ollama/Whisper) são simuladas nos testes.

## Estrutura

```
apiERP.py            # entrypoint de compatibilidade
app/
  config.py          # settings e validação de secrets
  main.py            # app, lifespan, handlers de erro
  schemas.py         # contratos Pydantic
  security.py        # autenticação Bearer
  infra/             # SQLAlchemy, modelos, pgvector, arquivos
  services/          # contextos, documentos, chat, RAG, LLM, ingestão
  routers/           # /contexts, /docs, /chat, /health
alembic/             # migrações de schema
scripts/             # migração Chroma -> pgvector
frontend/            # aplicação Streamlit (api_client, páginas, componentes)
tests/               # pytest com banco real e integrações mockadas
openspec/specs/      # especificações consolidadas por capability
openspec/changes/archive/  # change concluída e arquivada
```

Especificações e decisões seguem o fluxo SDD/OpenSpec do projeto.
