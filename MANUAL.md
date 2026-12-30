# Manual da Aplicação — Assistentes Multi-Contexto (RAG + pgvector)

> Documentação técnica completa do projeto: arquitetura, configuração, modelo de dados, mapas dos fluxos de dados, contrato da API e catálogo de todas as funções do código-fonte.
> Baseado no estado atual do repositório (`apiERP.py`, `app/`, `frontend/`, `scripts/`, `alembic/`, `tests/`).

---

## Sumário

1. [Visão geral e arquitetura](#1-visão-geral-e-arquitetura)
2. [Como executar](#2-como-executar)
3. [Configuração](#3-configuração)
4. [Modelo de dados](#4-modelo-de-dados)
5. [Mapas dos fluxos de dados](#5-mapas-dos-fluxos-de-dados)
6. [Contrato da API](#6-contrato-da-api)
7. [Catálogo de funções — Backend](#7-catálogo-de-funções--backend)
8. [Catálogo de funções — Frontend](#8-catálogo-de-funções--frontend)
9. [Catálogo de funções — Scripts e Alembic](#9-catálogo-de-funções--scripts-e-alembic)
10. [Suíte de testes](#10-suíte-de-testes)
11. [Limitações conhecidas e notas operacionais](#11-limitações-conhecidas-e-notas-operacionais)

---

## 1. Visão geral e arquitetura

A aplicação é um **assistente de chat com RAG (Retrieval-Augmented Generation)** organizado em **contextos independentes** (personas com base documental, histórico e cache próprios). O backend é FastAPI + PostgreSQL/pgvector + Ollama; o frontend é Streamlit.

| Camada | Tecnologia | Papel |
| --- | --- | --- |
| Entrypoint | `apiERP.py` → `app/main.py` | Compatibilidade de importação e execução (`uvicorn apiERP:app`) |
| API | FastAPI + Pydantic v2 | Rotas, validação, autenticação Bearer, handlers de erro |
| Domínio | `app/services/` | Contextos, documentos, ingestão, chat, cliente LLM |
| Infraestrutura | SQLAlchemy 2.0, psycopg 3, pgvector, `httpx` | PostgreSQL, vetores, arquivos, Ollama |
| Frontend | Streamlit + `httpx` | Chat, gestão de documentos e contextos |
| Migração | Alembic + `scripts/migrate_chroma_to_pg.py` | Schema inicial e importação do legado Chroma |

```mermaid
flowchart LR
  subgraph Cliente
    UI["Streamlit<br/>frontend/app.py"]
  end
  subgraph API["Backend FastAPI (apiERP:app)"]
    SEC["verify_token<br/>Bearer"]
    R["Routers<br/>system / contexts / docs / chat"]
    S["Services<br/>Contexts · Documents · Ingestion · Chat · LLM"]
    I["Infra<br/>db · file_store · vector_repo"]
  end
  subgraph Externo
    PG[("PostgreSQL + pgvector")]
    FS[("uploaded_files/")]
    OLL["Ollama<br/>/api/chat · /api/embed"]
  end

  UI -->|"HTTP + Bearer"| SEC --> R --> S --> I
  I --> PG
  I --> FS
  S -->|"httpx.AsyncClient / OllamaEmbeddings"| OLL
```

**Princípios de isolamento:** toda consulta vetorial, listagem de documentos, histórico e cache é restrita a `context_id`. O contexto ausente usa o padrão `erp`; um `context_id` inexistente ou inativo retorna `404` (sem fallback).

---

## 2. Como executar

### Pré-requisitos
- Python 3.12 com ambiente virtual local `./venv` (instalação: `./venv/bin/pip install -r requirements.txt`).
- PostgreSQL 16 com extensão `pgvector` (dimensão de embedding **768**).
- Servidor Ollama acessível em `OLLAMA_HOST`, com `EMBEDDING_MODEL` e o modelo de chat instalados.

### Inicialização

```bash
# 1. Aplicar schema (ou alembic upgrade head)
./venv/bin/alembic upgrade head

# 2. Iniciar a API (carrega settings no import; reiniciar após mudar .env)
./venv/bin/uvicorn apiERP:app --host 0.0.0.0 --port 8000

# 3. Instalar dependências do frontend no mesmo venv
./venv/bin/pip install -r frontend/requirements.txt

# 4. Iniciar o frontend em outro terminal
API_BASE_URL=http://127.0.0.1:8000 ./venv/bin/streamlit run frontend/app.py

# 5. Testes (PostgreSQL/pgvector real + integrações simuladas)
./venv/bin/pytest -q
```

> **Deploy acoplado:** `/chat/ask-stream-sse` emite tokens como JSON string (formato BREAKING). API e Streamlit devem ser reiniciados juntos para não misturar contratos antigo e novo.

Banco de testes isolado (porta 55432, ou `TEST_DATABASE_URL`):

```bash
docker run -d --name fastapi-chat-test-db \
  -e POSTGRES_USER=test -e POSTGRES_HOST_AUTH_METHOD=trust \
  -e POSTGRES_DB=fastapi_chat_test -p 55432:5432 pgvector/pgvector:pg16
```

Migração única do Chroma legado (`db_docs`) para Postgres:

```bash
DATABASE_URL=... API_TOKEN=... ./venv/bin/python scripts/migrate_chroma_to_pg.py \
  --chroma-dir db_docs --report migration_report.json
```

---

## 3. Configuração

`app/config.py` define `Settings(BaseSettings)` com `env_file=".env"`, `extra="ignore"` e `@lru_cache(maxsize=1)` em `get_settings()`. Variáveis de ambiente do processo têm precedência sobre o `.env`. **Alterar `.env` exige reiniciar a API e o Streamlit.**

| Variável | Padrão | Finalidade |
| --- | --- | --- |
| `API_TOKEN` | obrigatório | Token Bearer global; ausência aborta a inicialização |
| `DATABASE_URL` | obrigatório | URL SQLAlchemy do PostgreSQL |
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Endereço base do Ollama |
| `OLLAMA_MODEL` | `qwen3:30b` | **Modelo padrão efetivo** (precedência: `req.model` > `OLLAMA_MODEL` > `context.model`) |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Modelo de embeddings (dimensão 768) |
| `EMBEDDING_DIM` | `768` | Validado: somente 768 |
| `DEFAULT_CONTEXT_ID` | `erp` | Contexto usado quando `context_id` é omitido |
| `DEFAULT_K` | `3` | Chunks recuperados em contextos novos |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Divisão de texto em contextos novos (`overlap < size`) |
| `MAX_UPLOAD_MB` | `20` | Limite de upload (`max_upload_bytes`) |
| `OLLAMA_TIMEOUT_S` | `900.0` | Timeout do cliente `httpx` para `/api/chat` (connect/read/write/pool) |
| `OLLAMA_NUM_CTX` | `8192` | `options.num_ctx` enviado ao Ollama; deve deixar margem para `OLLAMA_NUM_PREDICT` + 512 tokens |
| `OLLAMA_NUM_PREDICT` | `2048` | `options.num_predict` enviado ao Ollama (limite de geração) |
| `OLLAMA_THINK` | `false` | Campo `think` do `/api/chat`; `true` habilita raciocínio (consome janela de contexto) |
| `WHISPER_MODEL` | `base` | Modelo local de transcrição de áudio |
| `UPLOAD_DIR` | `uploaded_files` | Diretório dos arquivos originais |
| `MIGRATION_REPORT_PATH` | `migration_report.json` | Relatório da migração Chroma |
| `API_BASE_URL` (frontend) | `http://127.0.0.1:8000` | URL da API consumida pelo Streamlit |
| `API_TIMEOUT_S` (frontend) | `960.0` | Timeout HTTP do frontend; recomendado `> OLLAMA_TIMEOUT_S` |
| `TEST_DATABASE_URL` (testes) | `postgresql+psycopg://test@127.0.0.1:55432/fastapi_chat_test` | Lida por `tests/conftest.py` **antes** dos imports da app; sobrescreve `DATABASE_URL` no processo de teste e é validada por guard de alvo (ver §10) |

**Precedência do modelo de resposta:** `AskRequest.model` → `OLLAMA_MODEL` → `Context.model`. `/health` reporta `settings.ollama_model`, coerente com o padrão efetivo.

---

## 4. Modelo de dados

```mermaid
erDiagram
  CONTEXTS ||--o{ DOCUMENTS : "context_id"
  CONTEXTS ||--o{ DOCUMENT_CHUNKS : "context_id"
  DOCUMENTS ||--o{ DOCUMENT_CHUNKS : "document_id"
  CONTEXTS ||--o{ CHAT_SESSIONS : "context_id"
  CHAT_SESSIONS ||--o{ CHAT_MESSAGES : "session_id + context_id"
  CONTEXTS ||--o{ RESPONSE_CACHE : "context_id"

  CONTEXTS {
    uuid id PK
    string slug UK
    string name
    text system_prompt
    string model
    bool is_default
    bool is_active
    int retrieval_k
    int chunk_size
    int chunk_overlap
    int corpus_version
  }
  DOCUMENTS {
    uuid id PK
    uuid context_id FK
    string title
    jsonb tags
    string source_type
    string original_filename
    text storage_path
    text extracted_text
  }
  DOCUMENT_CHUNKS {
    uuid id PK
    uuid document_id FK
    uuid context_id FK
    int chunk_index
    text content
    int page
    jsonb metadata
    vector embedding
  }
  CHAT_SESSIONS {
    string session_id PK
    uuid context_id PK,FK
    string user_id
  }
  CHAT_MESSAGES {
    bigint id PK
    string session_id
    uuid context_id FK
    string role
    text text
  }
  RESPONSE_CACHE {
    string key_hash PK
    uuid context_id FK
    string session_id
    text question
    string model
    int corpus_version
    text answer
  }
  MIGRATION_RECORDS {
    string source_id PK
    uuid target_document_id
    string status
    text reason
  }
```

| Tabela (`app/infra/models.py`) | Função | Índices relevantes |
| --- | --- | --- |
| `contexts` | Personas/assistentes e parâmetros de RAG | `slug` único; `uq_contexts_default` (parcial `is_default = true`) |
| `documents` | Documentos/textos e arquivos indexados | `ix_documents_tags` GIN sobre `tags` (JSONB) |
| `document_chunks` | Trechos + vetor de embedding (768) | `ix_chunks_document`; `ix_chunks_embedding_hnsw` (HNSW, `vector_cosine_ops`) |
| `chat_sessions` | Sessão por `(session_id, context_id)` + `user_id` | chave primária composta |
| `chat_messages` | Histórico cronológico `user`/`assistant` | FK composta para `chat_sessions`; `ix_messages_session` |
| `response_cache` | Cache por hash de contexto/sessão/pergunta/modelo/`corpus_version`/`PROMPT_VERSION` | `ix_cache_context_session` |
| `migration_records` | Controle idempotente da migração Chroma (`source_id`); `target_document_id` referencia o documento importado sem FK declarada | `source_id` PK |

---

## 5. Mapas dos fluxos de dados

### 5.1 Fluxo geral de ingestão (texto ou arquivo)

```mermaid
sequenceDiagram
  actor U as Usuário (Streamlit)
  participant F as Frontend (ApiClient)
  participant R as /docs/upload-file
  participant D as DocumentService
  participant X as ingestion.extract_text
  participant V as VectorRepository
  participant O as Ollama (/api/embed)
  participant P as PostgreSQL/pgvector

  U->>F: seleciona arquivo + contexto
  F->>R: POST multipart (Bearer)
  R->>R: lê em chunks de 1 MB, checa MAX_UPLOAD_MB
  R->>D: run_in_threadpool(create_file)
  D->>D: save_upload → uploaded_files/<uuid>.ext
  D->>X: extract_text(bytes, extensão)
  X-->>D: ExtractedText(text, pages?)
  D->>D: make_chunks(chunk_size, chunk_overlap)
  D->>V: add_chunks(document, chunks)
  V->>O: embed_documents([texto de cada chunk])
  O-->>V: vetores 768-d
  V->>P: INSERT documents + document_chunks + bump_corpus_version
  D-->>R: Document
  R-->>F: 201 {doc_id, filename, title}
```

**Extração por formato (`app/services/ingestion.py`):** `.txt` → UTF-8; `.docx` → `python-docx`; `.doc` → `textract` com fallback `olefile` + regex; `.pdf` → `PyPDF2` página a página (`ExtractedText.pages` preserva `source_page`); `.mp3/.wav/.m4a` → Whisper local serializado por `_WHISPER_SEMAPHORE`.

### 5.2 Fluxo de consulta e geração da resposta (RAG)

```mermaid
flowchart TD
  A["POST /chat/ask<br/>{session_id, user_id, question, model?, context_id?}"] --> B["verify_token"]
  B --> C["ContextService.resolve<br/>context_id ou 'erp' (404 se inativo)"]
  C --> D["model = req.model or settings.ollama_model or context.model"]
  D --> E["_cache_key = sha256<br/>(slug, sessão, pergunta normalizada, model, corpus_version, PROMPT_VERSION)"]
  E --> F{"use_cache?<br/>(somente /chat/ask)"}
  F -->|"hit"| G["ResponseCache.answer"]
  F -->|"miss"| H["VectorRepository.search<br/>embed_one(pergunta)"]
  H --> I["SELECT ... ORDER BY embedding <=> query<br/>WHERE context_id = ? LIMIT retrieval_k"]
  I --> J["build_prompt(context, question, hits)"]
  J --> K["OllamaClient.ask / stream<br/>POST /api/chat"]
  K --> L["resposta"]
  G --> M["_save_history"]
  L --> M
  L -->|"apenas /chat/ask"| N["_save_cache"]
  M --> O["JSON AskResponse ou StreamingResponse"]
```

**Composição do prompt (`app/services/llm.py:24`):**
```
{system_prompt}

Use APENAS as informações abaixo para responder. Se a resposta não estiver na base, diga que não sabe.
Formate a resposta em Markdown estruturado, usando títulos, listas, negrito e blocos de código quando fizer sentido.
---
Título: {hit.title} | Página: {hit.source_page}   (quando disponíveis)
{hit.content}
---
Pergunta: {question}
```

`PROMPT_VERSION` (`markdown-formatting-v1`) entra na chave de cache para invalidar respostas geradas sem a nova diretriz, sem alterar `corpus_version`.

### 5.3 Fluxo de streaming SSE (estado atual do código)

```mermaid
sequenceDiagram
  participant UI as frontend/pages/chat.py
  participant AC as ApiClient.ask_stream
  participant RT as /chat/ask-stream-sse
  participant CS as ChatService.stream
  participant LL as OllamaClient.stream
  participant O as Ollama (/api/chat, stream=true)

  UI->>AC: ask_stream(payload sem "model")
  AC->>RT: POST /chat/ask-stream-sse (Bearer)
  RT->>CS: service.stream(req) (use_cache=False)
  CS->>LL: stream(prompt, model)
  LL->>O: POST /api/chat {"model", "messages", "stream": true}
  loop cada linha NDJSON do Ollama
    O-->>LL: {"message":{"content": token}}
    LL-->>CS: yield token
    CS->>CS: collected.append(token)
    CS-->>RT: yield token
    RT-->>AC: data: {json.dumps(token, ensure_ascii=False)}\n\n
    AC-->>UI: yield json.loads(line[5:]) (preserva \n, \r, espaços e Unicode)
    UI->>UI: placeholder.markdown(texto) + st.caption("Gerando resposta…")
  end
  UI->>UI: st.rerun() (carrega histórico persistido)
  CS->>CS: _save_history(session, context, "".join(collected))
```

> **Contrato implementado:** `/chat/ask-stream-sse` emite cada token como **string JSON** no campo `data:` e `/chat/ask-stream` declara `text/markdown; charset=utf-8`. Mudança **BREAKING** para consumidores externos que esperavam `data: <texto>`; backend e frontend devem ser implantados juntos.

### 5.4 Fluxo de autenticação, contextos e health

```mermaid
flowchart LR
  U["Streamlit<br/>token_input"] -->|"Bearer"| V["verify_token<br/>comparação com API_TOKEN"]
  V -->|"401 + limpeza do token"| U
  V --> OK["Rotas protegidas<br/>/chat, /docs, /contexts"]
  H["GET /health (público)"] --> S["get_settings() + database_is_available()"]
  S -->|"{status, default_model, default_context, db_status, time}"| U
```

Na inicialização, `lifespan` (`app/main.py`) executa `seed_contexts()`, que cria de forma idempotente `erp`, `specs-sdd`, `estudos`, `suporte` e `audio-reunioes` com `model = settings.ollama_model`, preservando personalizações existentes.

### 5.5 Fluxo da migração Chroma → PostgreSQL

```mermaid
flowchart LR
  C[("db_docs/chroma.sqlite3<br/>collection 'langchain'")] --> R["_read_chroma"]
  R --> V["_validate<br/>(conteúdo vazio / arquivo ausente)"]
  V -->|"válido"| M["make_chunks + embedder + VectorRepository.add_chunks"]
  V -->|"inválido"| S["MigrationRecord(status='skipped', reason)"]
  M --> D["Document + chunks + MigrationRecord(status='imported')"]
  D --> P[("PostgreSQL/pgvector")]
  S --> P
  D --> REP["migration_report.json"]
  S --> REP
```

A migração é **idempotente por `source_id`** e isola falhas por registro (`db.rollback()` sem abortar o lote).

---

## 6. Contrato da API

Todas as rotas, exceto `GET /health`, exigem `Authorization: Bearer <API_TOKEN>` (`app/security.py`). Erros seguem `{"detail": "..."}` com códigos 400, 401, 404, 409, 413, 422, 502/504 (`AppError` + handlers em `app/main.py`).

| Método | Rota | Request | Response | Descrição |
| --- | --- | --- | --- | --- |
| `GET` | `/health` | — | `HealthResponse` | Status público, `default_model`, `default_context`, `db_status`, `time` |
| `GET` | `/contexts` | — | `list[ContextResponse]` | Contextos ativos |
| `POST` | `/contexts` | `ContextCreate` | `ContextResponse` (201) | Cria contexto (slug único) |
| `GET` | `/contexts/{slug}` | — | `ContextResponse` | Consulta contexto |
| `PUT` | `/contexts/{slug}` | `ContextUpdate` | `ContextResponse` | Atualiza persona/modelo/parâmetros |
| `DELETE` | `/contexts/{slug}` | — | 204 | Remoção lógica (exceto padrão) |
| `POST` | `/docs/upload` | `DocUpload` | `DocSummary` (201) | Upload de texto |
| `POST` | `/docs/upload-multiple` | `MultiDocUpload` | `{"status","total_docs","documents"}` (201) | Upload de vários textos |
| `POST` | `/docs/upload-file` | `multipart/form-data` (`file`, `title`, `tags`, `context_id`) | `{"status","doc_id","filename","title"}` (201) | Upload de arquivo |
| `GET` | `/docs/list` | `context_id`, `page`, `page_size`, `tags` | `DocListResponse` | Listagem paginada |
| `GET` | `/docs/search` | `query`, `context_id`, `k`, `tags` | `list[SearchResult]` | Busca por similaridade |
| `GET` | `/docs/count` | `context_id`, `tags` | `CountResponse` | Total e contagem por tag |
| `PUT` | `/docs/update/{doc_id}` | `DocUpdate` + `context_id` | `DocSummary` | Edita título/tags |
| `DELETE` | `/docs/{doc_id}` | `context_id` | 204 | Remove documento e arquivo |
| `DELETE` | `/docs/file/{doc_id}` | `context_id` | 204 | Alias legado de remoção |
| `GET` | `/docs/download/{doc_id}` | `context_id` | `FileResponse` | Baixa arquivo original |
| `POST` | `/chat/ask` | `AskRequest` | `AskResponse` | Resposta completa (usa cache) |
| `POST` | `/chat/ask-stream` | `AskRequest` | `text/markdown; charset=utf-8` (stream) | Tokens progressivos de Markdown |
| `POST` | `/chat/ask-stream-sse` | `AskRequest` | `text/event-stream` | Eventos `data: <json-string>\n\n` (BREAKING: token codificado como JSON string) |
| `GET` | `/chat/history/{session_id}` | `context_id` | `HistoryResponse` | Histórico cronológico |

**Schemas principais (`app/schemas.py`):** `AskRequest(session_id, user_id, question, model?, context_id?)`, `AskResponse(session_id, answer, context_id)`, `ContextCreate`/`ContextUpdate`/`ContextResponse`, `DocUpload`/`MultiDocUpload`/`DocUpdate`/`DocSummary`/`DocListResponse`, `SearchResult`, `CountResponse`, `HistoryResponse`, `MessageResponse`, `HealthResponse`.

---

## 7. Catálogo de funções — Backend

### `apiERP.py` e `app/main.py`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `app/main.py:25` | `lifespan(_)` | Context manager de startup: executa `seed_contexts` em threadpool antes de servir requisições |
| `app/main.py:39` | `handle_app_error(_, exc)` | Converte `AppError` em JSON com `detail` e `status_code` |
| `app/main.py:44` | `handle_validation_error(_, exc)` | Converte erros de validação Pydantic em 400 estruturado |
| `app/main.py:57` | `handle_http_error(_, exc)` | Normaliza `StarletteHTTPException` em JSON sem detalhes internos |
| `app/main.py:63` | `handle_unexpected_error(_, exc)` | Registra exceção inesperada no log e responde 500 genérico |

### `app/config.py`, `app/errors.py`, `app/security.py`, `app/utils.py`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `app/config.py:41` | `Settings.validate_embedding_dim` | Validador de campo: exige `embedding_dim == 768` |
| `app/config.py:48` | `Settings.validate_chunk_overlap` | Validador: `0 <= chunk_overlap < chunk_size` |
| `app/config.py:55` | `Settings.max_upload_bytes` | Propriedade: `max_upload_mb * 1024 * 1024` |
| `app/config.py:59` | `Settings.safe_database_url` | Propriedade: mascara credenciais da URL para logs/health |
| `app/config.py:65` | `get_settings()` | Retorna `Settings` em cache (`@lru_cache(maxsize=1)`) |
| `app/errors.py:7` | `AppError.__init__(status_code, detail)` | Erro de domínio com código HTTP e mensagem segura |
| `app/security.py:14` | `verify_token(credentials)` | Dependência FastAPI: compara Bearer com `settings.api_token` ou lança 401 |
| `app/utils.py:6` | `normalize_tags(tags)` | Apara, remove vazias e duplicatas preservando ordem e caixa |

### `app/infra/`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `app/infra/db.py:27` | `get_db()` | Dependência FastAPI que abre/fecha `SessionLocal` por requisição |
| `app/infra/db.py:33` | `database_is_available()` | Executa `SELECT 1` e devolve booleano (usado por `/health`) |
| `app/infra/file_store.py:16` | `sanitize_filename(filename)` | Valida nome/extensão permitida; retorna `(base, extensão)` |
| `app/infra/file_store.py:29` | `max_bytes(settings)` | Devolve o limite de upload em bytes |
| `app/infra/file_store.py:33` | `save_upload(filename, data, settings)` | Valida tamanho/nome e grava `uploaded_files/<uuid>.ext`; retorna `(path, nome_original)` |
| `app/infra/file_store.py:50` | `resolve_stored_path(storage_path, settings)` | Garante que o caminho fique dentro de `UPLOAD_DIR` (previne path traversal) |
| `app/infra/file_store.py:60` | `delete_stored_file(storage_path, settings)` | Remove o arquivo físico se for seguro e existir |
| `app/infra/vector_repo.py:48` | `_ollama_embeddings(base_url, model)` | Cache de instância `OllamaEmbeddings` por `(base_url, model)` |
| `app/infra/vector_repo.py:52` | `default_embedder(texts)` | Gera embeddings via Ollama e valida dimensão 768 |
| `app/infra/vector_repo.py:71` | `VectorRepository.__init__(db, embedder, settings)` | Injeta sessão, embedder (padrão: `default_embedder`) e configuração |
| `app/infra/vector_repo.py:81` | `VectorRepository.embed_one(text)` | Embedding de um texto com validação de dimensão |
| `app/infra/vector_repo.py:87` | `VectorRepository.add_chunks(document, chunks)` | Gera embeddings em lote e insere `DocumentChunk` com metadados |
| `app/infra/vector_repo.py:116` | `VectorRepository.search(context_id, query, k, tags)` | Busca cosseno restrita ao contexto (e tags opcionais), limitada a `k ≤ 50` |
| `app/infra/vector_repo.py:154` | `VectorRepository.update_metadata(document)` | Propaga `title`/`tags` alterados aos metadados dos chunks |
| `app/infra/vector_repo.py:163` | `VectorRepository.bump_corpus_version(context_id)` | Incrementa `corpus_version` para invalidar o cache do contexto |
| `app/infra/vector_repo.py:171` | `get_vector_repository(db)` | Dependência injetável do repositório vetorial |

### `app/routers/`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `app/routers/system.py:17` | `health()` | Retorna `status`, `default_model`, `default_context`, `db_status` e `time` sem segredos |
| `app/routers/contexts.py:21` | `create_context(payload, db)` | Cria contexto via `ContextService.create` (201) |
| `app/routers/contexts.py:29` | `list_contexts(db)` | Lista contextos ativos |
| `app/routers/contexts.py:34` | `get_context(slug, db)` | Consulta um contexto por slug |
| `app/routers/contexts.py:39` | `update_context(slug, payload, db)` | Atualiza contexto existente |
| `app/routers/contexts.py:48` | `delete_context(slug, db)` | Remoção lógica (204) |
| `app/routers/docs.py:39` | `_service(db, vectors)` | Monta `DocumentService` como dependência |
| `app/routers/docs.py:46` | `_context(db, context_id)` | Resolve contexto da requisição (ou padrão) |
| `app/routers/docs.py:51` | `upload_doc(payload, db, service)` | Upload de texto único (compatibilidade) |
| `app/routers/docs.py:74` | `upload_multiple(payload, db, service)` | Upload de múltiplos textos |
| `app/routers/docs.py:101` | `upload_file(file, title, tags, context_id, db, service)` | Lê upload assíncrono em blocos de 1 MB, valida limite e delega `create_file` ao threadpool |
| `app/routers/docs.py:137` | `list_docs(context_id, page, page_size, tags, db, service)` | Listagem paginada com filtro de tags |
| `app/routers/docs.py:149` | `search_docs(query, context_id, k, tags, db, service)` | Busca vetorial de chunks |
| `app/routers/docs.py:161` | `count_docs(context_id, tags, db, service)` | Contagem total e por tag |
| `app/routers/docs.py:171` | `update_doc(doc_id, payload, context_id, db, service)` | Atualiza título/tags e metadados dos chunks |
| `app/routers/docs.py:183` | `delete_doc(doc_id, context_id, db, service)` | Remove documento, chunks e arquivo |
| `app/routers/docs.py:194` | `delete_file(doc_id, context_id, db, service)` | Alias legado de `DELETE /docs/{doc_id}` |
| `app/routers/docs.py:206` | `download_file(doc_id, context_id, db, service)` | Entrega arquivo original com `FileResponse` |
| `app/routers/chat.py:26` | `_service(db, vectors, llm)` | Monta `ChatService` com DB, vetores e cliente LLM |
| `app/routers/chat.py:35` | `ask_question(req, service)` | `POST /chat/ask`: resposta completa com cache |
| `app/routers/chat.py:43` | `ask_question_stream(req, service)` | `POST /chat/ask-stream`: `StreamingResponse` `text/markdown; charset=utf-8` |
| `app/routers/chat.py:53` | `ask_sse(req, service)` | `POST /chat/ask-stream-sse`: emissor interno `events()` em `text/event-stream` |
| `app/routers/chat.py:57` | `events()` | Gerador assíncrono que formata cada token como `data: {json.dumps(token, ensure_ascii=False)}\n\n` |
| `app/routers/chat.py:65` | `get_history(session_id, context_id, service)` | Retorna histórico cronológico da sessão/contexto |

### `app/services/`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `app/services/contexts.py:60` | `_validate_chunking(chunk_size, chunk_overlap)` | Valida `0 <= overlap < size` ou lança 400 |
| `app/services/contexts.py:68` | `ContextService.__init__(db, settings)` | Inicializa serviço de contextos |
| `app/services/contexts.py:72` | `ContextService.resolve(context_id)` | Resolve contexto ativo pelo slug ou usa padrão `erp` (404 se inválido) |
| `app/services/contexts.py:82` | `ContextService.list()` | Lista contextos ativos ordenados por slug |
| `app/services/contexts.py:89` | `ContextService.get(slug)` | Busca contexto por slug (404 se ausente/inativo) |
| `app/services/contexts.py:95` | `ContextService.create(payload)` | Cria contexto com `model = payload.model or settings.ollama_model`; 409 em slug duplicado |
| `app/services/contexts.py:117` | `ContextService.update(slug, payload)` | Aplica campos não nulos; impede desativar o contexto padrão |
| `app/services/contexts.py:134` | `ContextService.remove(slug)` | Marca `is_active=False` (remoção lógica); bloqueia o padrão |
| `app/services/contexts.py:142` | `seed_contexts(session_factory, settings)` | Cria os 5 contextos iniciais uma única vez com `model = settings.ollama_model`, sem sobrescrever customizações |
| `app/services/documents.py:21` | `make_chunks(extracted, chunk_size, chunk_overlap)` | Divide texto/páginas com `RecursiveCharacterTextSplitter`, preservando `source_page` |
| `app/services/documents.py:55` | `DocumentService.__init__(db, vectors, settings)` | Inicializa serviço de documentos |
| `app/services/documents.py:65` | `DocumentService._get(doc_id, context)` | Busca documento garantindo escopo do contexto (404) |
| `app/services/documents.py:75` | `DocumentService._insert(...)` | Persiste `Document`, chunks vetoriais e incrementa `corpus_version` |
| `app/services/documents.py:106` | `DocumentService.create_text(...)` | Insere documento textual |
| `app/services/documents.py:117` | `DocumentService.create_file(...)` | Salva arquivo, extrai texto e insere; faz rollback e limpa arquivo em caso de erro |
| `app/services/documents.py:143` | `DocumentService.list(context, page, page_size, tags)` | Listagem paginada com filtro JSONB por tags |
| `app/services/documents.py:174` | `DocumentService._summary(document, context_slug)` | Converte ORM em `DocSummary` |
| `app/services/documents.py:186` | `DocumentService.search(context, query, k, tags)` | Busca vetorial e converte em `SearchResult` |
| `app/services/documents.py:208` | `DocumentService.update(doc_id, context, payload)` | Atualiza título/tags, propaga metadados e bumpa `corpus_version` |
| `app/services/documents.py:222` | `DocumentService.delete(doc_id, context)` | Remove documento, bumpa versão e apaga arquivo físico (idempotente) |
| `app/services/documents.py:241` | `DocumentService.count(context, tags)` | Conta documentos e agrega ocorrências por tag |
| `app/services/ingestion.py:27` | `_load_whisper(model_name)` | Carrega modelo Whisper sob demanda com `@lru_cache(maxsize=1)` |
| `app/services/ingestion.py:34` | `_decode(data)` | Decodifica bytes UTF-8 ou lança 422 |
| `app/services/ingestion.py:41` | `_extract_doc_with_olefile(path)` | Fallback para `.doc` via fluxo `WordDocument` + regex |
| `app/services/ingestion.py:67` | `_extract_doc(data)` | Extrai `.doc` com `textract`, caindo no fallback OLE |
| `app/services/ingestion.py:86` | `_extract_audio(data, suffix)` | Transcreve áudio com Whisper, serializado por semáforo e limpando o temporário |
| `app/services/ingestion.py:101` | `extract_text(data, suffix)` | Despacha extração conforme extensão; retorna `ExtractedText(text, pages?)` |
| `app/services/chat.py:25` | `ChatService.__init__(db, vectors, llm, settings)` | Inicializa orquestração de chat |
| `app/services/chat.py:38` | `ChatService._normalize_question(question)` | Normaliza pergunta (strip, minúsculas, espaços colapsados) para cache |
| `app/services/chat.py:41` | `ChatService._cache_key(context, session_id, question, model)` | SHA-256 de `slug`, sessão, pergunta normalizada, `model`, `corpus_version` e `PROMPT_VERSION` |
| `app/services/chat.py:57` | `ChatService._prepare(req, use_cache)` | Resolve contexto/modelo, consulta cache (quando habilitado) ou monta prompt com `k` chunks |
| `app/services/chat.py:76` | `ChatService._save_cache(context, key, req, model, answer)` | Persiste resposta em `ResponseCache` se ainda não existir |
| `app/services/chat.py:93` | `ChatService._save_history(context, req, answer)` | Garante `ChatSession` e grava par `user`/`assistant` em `ChatMessage` |
| `app/services/chat.py:123` | `ChatService.ask(req)` | Fluxo completo com cache: `_prepare` → `llm.ask` → `_save_cache` → `_save_history` |
| `app/services/chat.py:139` | `ChatService.stream(req)` | Fluxo streaming sem cache: `_prepare` → `llm.stream` (yield) → `_save_history` |
| `app/services/chat.py:151` | `ChatService.history(session_id, context_id)` | Consulta mensagens ordenadas por `id` |
| `app/services/llm.py` | `PROMPT_VERSION`, `MARKDOWN_FORMAT_INSTRUCTION` | Constantes que versionam o cache e orientam formatação Markdown estruturada |
| `app/services/llm.py` | `prompt_chars_budget(settings)` | Calcula o limite conservador de caracteres do prompt a partir de `num_ctx`, `num_predict` e reserva de 512 tokens |
| `app/services/llm.py` | `build_prompt(context, question, hits, settings)` | Monta prompt com `system_prompt`, regra "Use APENAS...", diretriz Markdown, `title`/`source_page` e pergunta, limitando trechos ao orçamento (422 se base não couber) |
| `app/services/llm.py` | `OllamaClient.__init__(settings)` | Cria `httpx.AsyncClient` com `base_url=ollama_host` e `timeout=ollama_timeout_s` |
| `app/services/llm.py` | `OllamaClient._content(payload)` | Extrai `message.content` da resposta do Ollama |
| `app/services/llm.py` | `OllamaClient._payload(prompt, model, stream)` | Monta corpo de `/api/chat` com `options` (`num_ctx`, `num_predict`) e `think` |
| `app/services/llm.py` | `OllamaClient._validate_completion(done_reason, content)` | Exige `done_reason == "stop"` e conteúdo não vazio; falha com AppError 502 caso contrário |
| `app/services/llm.py` | `OllamaClient.ask(prompt, model)` | `POST /api/chat` (`stream=False`), mapeia timeout/HTTP inválido/conclusão incompleta para AppError 504/502 |
| `app/services/llm.py` | `OllamaClient.stream(prompt, model)` | `POST /api/chat` (`stream=True`), faz yield de cada token NDJSON e valida `done_reason` ao final |
| `app/services/llm.py` | `OllamaClient.aclose()` | Fecha o `httpx.AsyncClient` |
| `app/services/llm.py` | `get_llm_client()` | Dependência injetável do cliente Ollama |

---

## 8. Catálogo de funções — Frontend

### `frontend/app.py`, `frontend/ui_common.py`, `frontend/components/`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `frontend/app.py:11` | `render_shell()` | Ajusta `sys.path`, inicializa estado/sidebar, consulta `/health` (cache 30 s), restaura token e despacha a área selecionada |
| `frontend/app.py:36` | `save_token()` | Callback que salva `token_input.strip()` em `session_state["api_token"]` |
| `frontend/ui_common.py:10` | `parse_tags(raw)` | Converte string separada por vírgula em lista de tags |
| `frontend/ui_common.py:15` | `context_selector(client, label)` | Carrega `list_contexts`, mantém `erp` como padrão e grava seleção em `session_state` |
| `frontend/components/token_storage/__init__.py:20` | `read_or_write_token(token)` | Ponte opcional com `localStorage` via componente customizado; devolve token restaurado |

### `frontend/api_client.py`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `frontend/api_client.py:15` | `get_api_base_url()` | Lê `API_BASE_URL` com fallback `http://127.0.0.1:8000` |
| `frontend/api_client.py:15` | `DEFAULT_API_TIMEOUT_S` | Padrão `960.0` s (`> OLLAMA_TIMEOUT_S`) |
| `frontend/api_client.py:24` | `get_api_timeout()` | Lê `API_TIMEOUT_S` com fallback `960.0` |
| `frontend/api_client.py:35` | `ApiError.__init__(status_code, detail)` | Erro HTTP traduzido para a UI |
| `frontend/api_client.py:44` | `ApiClient.__init__(base_url, token, timeout)` | Configura `httpx.Client` com base URL, Bearer e timeout |
| `frontend/api_client.py:55` | `ApiClient._headers()` | Monta cabeçalho `Authorization: Bearer ...` |
| `frontend/api_client.py:61` | `ApiClient._detail(response)` | Extrai `detail` do JSON de erro |
| `frontend/api_client.py:71` | `ApiClient._handle(response)` | Traduz status HTTP (401/403/404/409/413/422/5xx) em `ApiError` legível |
| `frontend/api_client.py:90` | `ApiClient._request(method, path, **kwargs)` | Executa requisição, aplica `_handle` e devolve JSON |
| `frontend/api_client.py:105` | `ApiClient.list_contexts()` | `GET /contexts` |
| `frontend/api_client.py:108` | `ApiClient.create_context(payload)` | `POST /contexts` |
| `frontend/api_client.py:111` | `ApiClient.update_context(slug, payload)` | `PUT /contexts/{slug}` |
| `frontend/api_client.py:114` | `ApiClient.delete_context(slug)` | `DELETE /contexts/{slug}` |
| `frontend/api_client.py:118` | `ApiClient.ask(payload)` | `POST /chat/ask` |
| `frontend/api_client.py:121` | `ApiClient.ask_stream(payload)` | `POST /chat/ask-stream-sse`; decodifica cada `data:` com `json.loads`, preservando `\n`, `\r`, espaços e Unicode; payload inválido vira `ApiError(502)` |
| `frontend/api_client.py:146` | `ApiClient.health()` | `GET /health` com timeout de 5 s |
| `frontend/api_client.py:157` | `ApiClient.history(session_id, context_id)` | `GET /chat/history/{session_id}` |
| `frontend/api_client.py:165` | `ApiClient.upload_text(payload)` | `POST /docs/upload` |
| `frontend/api_client.py:168` | `ApiClient.upload_file(...)` | `POST /docs/upload-file` (multipart) |
| `frontend/api_client.py:187` | `ApiClient.list_docs(...)` | `GET /docs/list` |
| `frontend/api_client.py:203` | `ApiClient.search(...)` | `GET /docs/search` |
| `frontend/api_client.py:215` | `ApiClient.count(...)` | `GET /docs/count` |
| `frontend/api_client.py:221` | `ApiClient.update_doc(...)` | `PUT /docs/update/{doc_id}` |
| `frontend/api_client.py:229` | `ApiClient.delete_doc(...)` | `DELETE /docs/{doc_id}` |
| `frontend/api_client.py:233` | `ApiClient.download(...)` | `GET /docs/download/{doc_id}`; extrai nome do `Content-Disposition` |

### `frontend/pages/`

| Local | Função | Breve explicação |
| --- | --- | --- |
| `frontend/pages/chat.py:6` | `render(client)` | Seletor de contexto, `session_id`/`user_id` normalizados (`.strip() or padrão`), histórico e streaming via `st.markdown` sem cursor, com `st.caption` separado e `st.rerun()` ao final |
| `frontend/pages/documents.py:6` | `render(client)` | Abas Enviar/Listar/Buscar: aviso ao enviar arquivo sem seleção, `list_docs`/`count` sob demanda (critérios/contexto/atualização explícita) e estado de busca limpo ao trocar contexto/consulta/tags |
| `frontend/pages/contexts.py:6` | `render(client)` | Cartões de contextos e abas Criar/Editar/Remover; edição normaliza `name`/`system_prompt` e envia `model: null` quando vazio |

---

## 9. Catálogo de funções — Scripts e Alembic

| Local | Função | Breve explicação |
| --- | --- | --- |
| `alembic/env.py:23` | `run_migrations_offline()` | Gera SQL de migração sem conexão ativa |
| `alembic/env.py:35` | `run_migrations_online()` | Executa migrações com engine conectada ao `DATABASE_URL` |
| `alembic/versions/0001_initial_schema.py:23` | `upgrade()` | Cria extensão `vector` e as 7 tabelas/índices iniciais |
| `alembic/versions/0001_initial_schema.py:214` | `downgrade()` | Remove as tabelas criadas pela revisão inicial |
| `scripts/migrate_chroma_to_pg.py:37` | `_read_chroma(chroma_dir)` | Lê registros da collection `langchain` do Chroma legado |
| `scripts/migrate_chroma_to_pg.py:66` | `_legacy_tags(raw)` | Converte tags legadas `"a,b"` em lista normalizada |
| `scripts/migrate_chroma_to_pg.py:75` | `_validate(record)` | Rejeita conteúdo vazio ou arquivo referenciado inexistente |
| `scripts/migrate_chroma_to_pg.py:86` | `migrate(chroma_dir, session_factory, embedder, report_path, settings)` | Importa registros válidos, registra ignorados/falhas em `migration_records`, grava relatório JSON e é idempotente por `source_id` |
| `scripts/migrate_chroma_to_pg.py:191` | `main()` | CLI com `SessionLocal`, `default_embedder` e argumentos `--chroma-dir`/`--report` |

---

## 10. Suíte de testes

Os testes usam **PostgreSQL/pgvector real** no banco de testes (padrão `127.0.0.1:55432/fastapi_chat_test`, configurável por `TEST_DATABASE_URL`) e substituem Ollama/embeddings/Whisper por fakes determinísticos (`tests/conftest.py`). Antes de qualquer import de `apiERP`, `app.config` ou `app.infra.db`, `tests/conftest.py` sobrescreve `os.environ["DATABASE_URL"]` com `TEST_DATABASE_URL` ou o padrão local, ignorando uma `DATABASE_URL` de produção exportada no shell.

### Infraestrutura de testes

| Arquivo | Função | Breve explicação |
| --- | --- | --- |
| `tests/conftest.py:36` | `isolated_upload_dir(tmp_path, monkeypatch)` | Redireciona `upload_dir` para diretório temporário |
| `tests/conftest.py:41` | `assert_test_database(engine)` | Guard de DDL: exige host local (`127.0.0.1`/`localhost`) **e** (porta `55432` ou nome terminado em `_test`); levanta `RuntimeError` sem credenciais antes de qualquer `drop_all`/`create_all` |
| `tests/conftest.py:62` | `db_session()` | Chama `assert_test_database(engine)`, cria extensão `vector`, recria schema do zero e limpa ao final |
| `tests/conftest.py:76` | `client(db_session)` | `TestClient(app)` com lifespan ativo (seed) |
| `tests/conftest.py:82` | `fake_embedder(texts)` | Embedding determinístico bag-of-words (768-d) |
| `tests/conftest.py:100` | `FakeLLM.__init__()` | Inicializa registro de prompts, modelos e respostas |
| `tests/conftest.py:107` | `FakeLLM.ask(prompt, model)` | Devolve `resposta-N` e registra modelo recebido |
| `tests/conftest.py:114` | `FakeLLM.stream(prompt, model)` | Emite `"res"`, `"posta"` com controle de sincronia |
| `tests/conftest.py:125` | `fakes(db_session)` | Injeta `VectorRepository` com `fake_embedder` e `FakeLLM` via `dependency_overrides` |
| `tests/conftest.py:128` | `fake_repo(db)` | Fábrica do repositório vetorial de teste |
| `tests/conftest.py:141` | `client_with_fakes(fakes, db_session)` | `TestClient` com integrações externas simuladas |
| `tests/conftest.py:147` | `context_id_of(client, slug)` | Obtém UUID de contexto pela API |
| `tests/conftest.py:154` | `_auth()` | Cabeçalho Bearer de teste |
| `frontend/tests/fakes.py` | `FakeApiClient` (17 métodos) | Implementa a superfície de `ApiClient` com dados determinísticos, registro de chamadas e resposta Markdown multilinha espelhada no histórico |

### Casos de teste (backend)

| Arquivo | Casos cobertos |
| --- | --- |
| `tests/test_smoke.py` | Importação da app/health; falha rápida sem `API_TOKEN` |
| `tests/test_api_platform.py` | Rotas protegidas, contrato de erros, limite 413, `/health` sem detalhes internos, erros genéricos, timeout 504 e erro upstream 502 |
| `tests/test_contexts.py` | Idempotência do seed, seed usando `settings.ollama_model`, fallback para `erp`, CRUD e proteção do padrão |
| `tests/test_documents.py` | CRUD/tags/contagem, chunking com overlap, busca escopada por contexto/tags, upload/download/limpeza, transcrição de áudio, upload múltiplo, conteúdo vazio |
| `tests/test_chat.py` | Persona e RAG por contexto, prompt com diretriz Markdown e `title`/`source_page`, cache e invalidação por documento e por `PROMPT_VERSION`, histórico escopado, `/chat/ask-stream` (`text/markdown`) e SSE JSON com `\n\n`, não bloqueio durante streaming, precedência `OLLAMA_MODEL` > contexto, `req.model` explícito |
| `tests/test_cutover.py` | Ausência de dependência do Chroma em runtime; inicialização sem `db_docs/` |
| `tests/test_migration.py` | Migração idempotente, descarte de registro inválido e importação de tags |
| `tests/test_database_isolation.py` | Guard bloqueia URL de produção antes de `drop_all` sem expor senha, fixture `db_session` bloqueia antes de conectar, aceitação de alvos locais de teste, rejeição de host remoto/porta inválida e verificação de que o `engine` ignora `DATABASE_URL` de produção |

### Casos de teste (frontend)

| Arquivo | Casos cobertos |
| --- | --- |
| `frontend/tests/test_shell.py` | Execução sem `PYTHONPATH`, campos/sidebar, restauração de token (com `ApiClient` isolado), status da API, limpeza do token em 401, erro legível |
| `frontend/tests/test_api_client.py` | URL/timeout padrão (960 s) e customizados, Bearer, tradução de erros, SSE JSON com Markdown multilinha/aspas/acentos/`\r`, payload SSE inválido, `/health`, multipart, parse de filename |
| `frontend/tests/test_chat.py` | Seletor padrão `erp`, streaming Markdown com paridade streaming/histórico e sem cursor `▌`, identificadores em branco usando padrão, remoção de estado morto, nova conversa, erro legível, histórico por contexto |
| `frontend/tests/test_contexts.py` | Listagem em cartões, criação/edição, modelo vazio enviado como `null` e normalização de nome/prompt, validação local, slug duplicado, confirmação de remoção, proteção do padrão |
| `frontend/tests/test_documents.py` | Upload textual, aviso ao enviar arquivo sem seleção, erro exibido pelo shell, paginação/filtros, `list_docs`/`count` sob demanda, limpeza do estado de busca ao trocar critérios/contexto, edição/confirmação/download, resultados e estado vazio da busca |

---

## 11. Limitações conhecidas e notas operacionais

O manual acima descreve o **código atual**, já com as duas changes aplicadas:

| Change (status) | Problema resolvido |
| --- | --- |
| `test-database-isolation` (arquivada em `openspec/changes/archive/2026-12-26-test-database-isolation/`) | `tests/conftest.py` herdava `DATABASE_URL` de produção antes de `drop_all()`. Agora lê `TEST_DATABASE_URL` antes dos imports e valida o alvo com `assert_test_database(engine)` antes de qualquer DDL. |
| `frontend-api-stability-and-markdown` (arquivada em `openspec/changes/archive/2026-12-27-frontend-api-stability-and-markdown/`) | SSE perdia tokens com `\n` e quebrava Markdown; cursor `▌` no conteúdo; prompt sem diretriz de formato; `model=""` na edição de contexto; estados de busca/upload e chamadas redundantes. Agora usa JSON string no `data:`, `text/markdown`, `PROMPT_VERSION` no cache, renderização sem cursor, `st.rerun()` ao concluir e consultas sob demanda. |

**Pontos de atenção operacional:**
- **Deploy acoplado e reinício obrigatório:** `/chat/ask-stream-sse` mudou para JSON string (BREAKING para clientes externos); reinicie **API e Streamlit juntos**. `get_settings()` usa `@lru_cache` e `app/infra/db.py` cria o `engine` no import, então qualquer alteração em `.env` ou `API_TIMEOUT_S` também exige reinício de ambos.
- **DDL destrutivo:** proibido fora da fixture `db_session` protegida por `assert_test_database`; operações manuais exigem validação prévia do alvo sem expor credenciais (`AGENTS.md`).
- **Timeouts:** `OLLAMA_TIMEOUT_S` padrão `900 s` e `API_TIMEOUT_S` padrão `960 s`; mantenha `API_TIMEOUT_S > OLLAMA_TIMEOUT_S`. No streaming, o timeout do `httpx` é por leitura de chunk (não tempo total). Embeddings e Whisper não usam `OLLAMA_TIMEOUT_S`.
- **Orçamento de geração:** `OLLAMA_NUM_CTX`/`OLLAMA_NUM_PREDICT`/`OLLAMA_THINK` são enviados em `options`/`think` ao `/api/chat`; o prompt RAG é limitado a `(num_ctx - num_predict - 512) * 2,5` caracteres. O padrão do servidor Ollama (`num_ctx=2048`) não é suficiente para contextos com `retrieval_k`/`chunk_size` elevados (ex.: `Suporte GNUCASH`, `k=12`/`6000`); aumente `OLLAMA_NUM_CTX` com cautela quanto à memória/VRAM no host ou reduza esses parâmetros do contexto. Gerações com `done_reason: "length"` ou conteúdo vazio falham com 502 e não são persistidas no histórico nem no cache; a alteração dessas variáveis exige reiniciar API e Streamlit juntos.
- **Documentos longos (livros):** a LLM recebe apenas `retrieval_k` chunks (padrão 3) de ~1000 caracteres selecionados por similaridade com a pergunta, dentro do orçamento de contexto; perguntas globais ("resuma o livro") não são suportadas de forma confiável. Ajuste `retrieval_k`/`chunk_size` por contexto ou `OLLAMA_NUM_CTX` no ambiente para perguntas pontuais.
- **Cache:** `ResponseCache` só é consultado em `/chat/ask` (streaming ignora cache); mudanças em documentos incrementam `corpus_version` e alterações no prompt mudam `PROMPT_VERSION`, invalidando entradas antigas.
- **Capturas da interface:** `chat.png` (chat com resposta Markdown) e `doc.png` (aba Documentos) ilustram o frontend no `README.md`.
