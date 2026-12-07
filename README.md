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
| `OLLAMA_MODEL` | Modelo padrão de chat |
| `EMBEDDING_MODEL` | Modelo de embeddings (padrão: `nomic-embed-text`) |
| `DEFAULT_CONTEXT_ID` | Contexto usado quando `context_id` é omitido (padrão: `erp`) |
| `DEFAULT_K` | Quantidade padrão de chunks recuperados |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | Tamanho e sobreposição dos chunks |
| `MAX_UPLOAD_MB` | Tamanho máximo de arquivo enviado |
| `OLLAMA_TIMEOUT_S` | Timeout das chamadas externas |
| `WHISPER_MODEL` | Modelo local do Whisper |
| `UPLOAD_DIR` | Diretório dos arquivos persistidos |
| `MIGRATION_REPORT_PATH` | Caminho do relatório da migração do Chroma |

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

## Contextos e assistentes

Cada contexto isola persona (`system_prompt`), modelo, base documental, histórico e cache. Quando `context_id` não é informado, usa-se o padrão `erp`; um contexto inexistente ou inativo retorna 404 (sem fallback).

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
| `POST` | `/chat/ask-stream` | Streaming de texto (`text/plain`) |
| `POST` | `/chat/ask-stream-sse` | Streaming SSE (`data: <token>\n\n`) |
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

O prompt combina a persona do contexto e apenas os trechos recuperados daquele contexto. O cache usa chave com contexto, sessão, pergunta normalizada, modelo e versão da base; qualquer mudança documental invalida a entrada.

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

Os testes usam PostgreSQL/pgvector real. Para subir um banco de teste local:

```bash
docker run -d --name fastapi-chat-test-db \
  -e POSTGRES_USER=test -e POSTGRES_HOST_AUTH_METHOD=trust \
  -e POSTGRES_DB=fastapi_chat_test -p 55432:5432 pgvector/pgvector:pg16
```

Defina `TEST_DATABASE_URL` para apontar para outro banco. Integrações externas (Ollama/Whisper) são simuladas nos testes.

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
tests/               # pytest com banco real e integrações mockadas
openspec/specs/      # especificações consolidadas por capability
openspec/changes/archive/  # change concluída e arquivada
```

Especificações e decisões seguem o fluxo SDD/OpenSpec do projeto.
