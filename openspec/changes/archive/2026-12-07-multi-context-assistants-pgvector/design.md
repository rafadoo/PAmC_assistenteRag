# Design

## Context

A análise de `apiERP.py` (445 linhas, sem testes) confirmou: prompt ERP fixo; `cache`/`history` em memória; `db.get_all()` e `db.persist()` inexistentes no `langchain-chroma==0.2.5` instalado; `tags` indefinido nos uploads e gravado como string; `get`/`delete` usando `id` de metadado em vez do ID do Chroma; 1 documento com conteúdo vazio e `file_path` órfão; `requests.post` e `whisper.transcribe` bloqueando rotas `async`; `/health` expondo `OLLAMA_HOST`. `SQLAlchemy==2.0.43` já existe; `pgvector`, `psycopg` e `langchain-postgres` não. A motivação completa está em `proposal.md`; o contrato observável está nos specs de `specs/`.

## Goals / Non-Goals

**Goals:**
- Substituir Chroma e estruturas voláteis por um único banco PostgreSQL com pgvector.
- Isolar persona, modelo, documentos, histórico e cache por contexto, mantendo compatibilidade quando `context_id` é omitido.
- Corrigir as falhas de execução e concorrência mapeadas, com contrato de erro previsível.
- Permitir importação única e auditável do estado atual de `db_docs`.

**Non-Goals:**
- RBAC por usuário/contexto: v1 mantém `API_TOKEN` único e global.
- Interface web/admin: gestão de contextos é feita somente pela API.
- Suporte a outros modelos de embedding além de `nomic-embed-text` nesta release.
- Migração de `uploaded_files/` órfãos: arquivos sem registro válido não são recuperados.
- Alteração do contrato de resposta de `/chat/ask`: campos existentes são preservados.

## Decisions

### 1. Acesso vetorial via SQLAlchemy Core + pgvector (sem `langchain-postgres`)

Usar `SQLAlchemy` + `psycopg[binary]` + extensão `pgvector` com coluna `vector(768)` e distância cosseno (`vector_cosine_ops`), implementando um repositório único para consultas e escrita. O LangChain continua apenas para embeddings e splitters.

- **Rationale**: consultas precisam de filtros combinados (`context_id`, `tags` JSONB) e score; SQL direto dá controle total e evita acoplamento a versão do adaptador do LangChain. Um único ORM serve contextos, documentos e sessões.
- **Alternatives**: `langchain-postgres/PGVector` (rejeitado por expor menos controle sobre filtros/score e adicionar dependência); manter Chroma (rejeitado pelos bugs e pela falta de filtros estruturados confiáveis).
- Dimensão 768 é validada na inicialização contra o modelo de embedding configurado.

### 2. Modelo de dados

Tabelas criadas por Alembic:

| Tabela | Campos principais | Índices |
| --- | --- | --- |
| `contexts` | `id uuid pk`, `slug unique`, `name`, `system_prompt`, `model`, `is_default`, `is_active`, `retrieval_k`, `chunk_size`, `chunk_overlap`, `created_at`, `updated_at` | unique(slug), partial unique(is_default) |
| `documents` | `id uuid pk`, `context_id fk`, `title`, `tags jsonb`, `source_type`, `original_filename`, `storage_path`, `extracted_text`, `created_at`, `updated_at` | btree(context_id), gin(tags) |
| `document_chunks` | `id uuid pk`, `document_id fk`, `context_id fk`, `chunk_index`, `content`, `page`, `metadata jsonb`, `embedding vector(768)` | hnsw(embedding vector_cosine_ops), btree(context_id, document_id) |
| `chat_sessions` | `session_id text`, `context_id fk`, `user_id`, `created_at`, `updated_at` | pk(session_id, context_id) |
| `chat_messages` | `id bigserial pk`, `session_id`, `context_id`, `role`, `text`, `created_at` | btree(session_id, context_id, id) |
| `response_cache` | `key_hash text pk`, `context_id`, `session_id`, `question`, `model`, `corpus_version`, `answer`, `created_at` | btree(context_id, session_id) |
| `migration_records` | `source_id text pk`, `target_document_id uuid`, `status`, `reason` | — |

`corpus_version` vive em `contexts.updated_at` (ou contador incrementado a cada mutação documental) e entra na chave de cache, eliminando respostas obsoletas sem varredura. `tags` é `jsonb` array em todas as camadas; strings legadas `"a,b"` são convertidas na migração.

### 3. Estratégia assíncrona

- Rotas `def` (FastAPI as executa em threadpool) para DB, extração e indexação.
- Rotas `async` usam `run_in_threadpool` para chamadas síncronas restantes (embeddings Ollama, Whisper, textract) e `httpx.AsyncClient` com streaming para `/api/chat`, substituindo `requests` e removendo `time.sleep`.
- Semáforo global limita transcrições Whisper simultâneas; modelo é carregado em `lifespan` (lazy, uma vez), não no import.
- Todo cliente externo usa `timeout` configurável.

### 4. Estrutura modular

`apiERP.py` permanece como entrypoint fino (`from app.main import app`). Novos módulos:

- `app/config.py`: `Settings` via pydantic-settings (`DATABASE_URL`, `API_TOKEN`, `OLLAMA_HOST`, `OLLAMA_MODEL`, `DEFAULT_CONTEXT_ID`, `CHUNK_SIZE`, `CHUNK_OVERLAP`, `MAX_UPLOAD_MB`, `OLLAMA_TIMEOUT_S`); falha rápida se `API_TOKEN`/`DATABASE_URL` ausentes.
- `app/main.py`: app, routers, handlers de exceção, `lifespan`.
- `app/schemas.py`: modelos Pydantic de request/response.
- `app/infra/{db,vector_repo,file_store}.py`, `app/services/{contexts,chat,documents,rag,ingestion,llm}.py`, `app/routers/{chat,docs,contexts,system}.py`.
- `alembic/` com revisão inicial; `scripts/migrate_chroma_to_pg.py`; `tests/` com fakes unitários e integração opcional (`TEST_DATABASE_URL`, skippada se pgvector indisponível).

### 5.Chunking e recuperação

`RecursiveCharacterTextSplitter` (`CHUNK_SIZE` padrão 1000, `CHUNK_OVERLAP` 150) aplicado ao texto já extraído. PDFs são extraídos página a página antes do split, preservando `page` no metadata; transcrições são tratadas como texto contínuo. IDs de chunk derivados de `document_id + chunk_index` para idempotência. Busca: `WHERE context_id = :ctx AND (:tags IS NULL OR tags ?| :tags) ORDER BY embedding <=> :query LIMIT :k`, retornando `score = 1 - distância`. Filtro de contexto é obrigatório no repositório — não existe caminho de busca sem ele.

### 6. Migração e cutover

Script lê a collection `langchain` de `db_docs` via Chroma (dependência temporária de migração), ignora `page_content` vazio, `file_path` inexistente e tags inválidas, normaliza tags, re-gera embeddings com `nomic-embed-text` (garante dimensão), cria documentos/chunks no contexto `erp` e grava `migration_records`. Relatório de importados/ignorados é salvo em arquivo. Execução é idempotente por `source_id`. Após validação, remove-se `chromadb`/`langchain-chroma` de `requirements.txt` e os imports em tempo de execução; `db_docs/` permanece como backup somente leitura.

### 7. Segurança e arquivos

`filename` é sanitizado com `Path(name).name`, validado contra whitelist de extensões e associado a UUID; leitura é limitada por contador de bytes. `FileResponse` usa apenas `storage_path` validado dentro de `UPLOAD_DIR`. `/health` deixou de expor `OLLAMA_HOST`. Handlers globais convertem exceções em JSON com `detail`, sem stack trace nem dados de conexão.

Nota de implementação: `textract` foi removido de `requirements.txt` porque sua dependência `six~=1.12.0` quebra `six.moves` no Python 3.12; a extração `.doc` usa `olefile` como fallback e aproveita `textract` quando ele estiver disponível no ambiente.

## Risks / Trade-offs

- [Dados legados descartados na migração] → manter `db_docs/` intacto e gerar relatório antes do cutover.
- [Ollama fora do ar durante a migração] → re-embarcar exige disponibilidade; script é reexecutável e falha com mensagem clara.
- [Filtros + HNSW podem perder recall] → índices btree/GIN complementares; medir com consultas representativas e ajustar `ef_search` se necessário.
- [Whisper consome CPU e GIL] → semáforo e offload para threadpool; migrar para processo dedicado se a contenção se tornar relevante.
- [Cutover sem leitura dupla] → janela curta de indisponibilidade; rollback exige restaurar backup do Chroma e requisitos anteriores.
- [Cache obsoleto] → versão do corpus por contexto incluída na chave; invalidada em qualquer mutação documental.
- [Token global sem RBAC] → risco aceito; separação é por contexto no payload, não por identidade.
- [Divergência de dimensão do embedding] → validação na startup e rejeição de vetores inválidos.

## Migration Plan

1. Aplicar revisão Alembic inicial (criação de tabelas e extensão `pgvector`).
2. Instalar novas dependências no venv local (`./venv/bin/pip`); executar seed idempotente dos contextos.
3. Com Chroma ainda disponível, executar `scripts/migrate_chroma_to_pg.py` e revisar o relatório.
4. Rodar `./venv/bin/pytest` (unitários e integração quando `TEST_DATABASE_URL` existir) e validar manualmente `/docs/list`, `/docs/count`, upload e chat.
5. Implantar nova versão com cutover; confirmar health e consultas RAG por contexto.
6. Remover dependências Chroma de `requirements.txt` e desativar imports legados; manter `db_docs/` como backup.
7. Rollback: restaurar `requirements.txt` e `apiERP.py` anteriores, reativar `db_docs` e reaplicar revisão Alembic anterior (`downgrade`).

## Open Questions

- Política de retenção/TTL do cache de respostas pode ser ajustada após medir volume; não altera o contrato descrito nos specs.
