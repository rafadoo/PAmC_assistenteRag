# Proposal

## Why

Hoje o sistema é um assistente único de ERP: o prompt é fixo (`"Você é um assistente do ERP"`), o cache e o histórico são dicionários em memória e a base vetorial usa Chroma. A análise do código confirmou falhas que impedem o uso confiável da API: `db.get_all()` e `db.persist()` não existem no `langchain-chroma==0.2.5` instalado, os uploads referenciam uma variável `tags` inexistente, e `get`/`delete`/`download` usam um `id` de metadado que não corresponde ao ID do Chroma. A base real contém apenas 1 documento, com conteúdo vazio e `file_path` apontando para um arquivo inexistente. Ao mesmo tempo, há necessidade de atender domínios distintos (ERP, Specs SDD, Estudos, Suporte, Áudio/Reuniões) com personas, modelos e conhecimento isolados.

## What Changes

- Introduzir o conceito de **contexto/assistente** (`context_id`/slug) com persona (`system_prompt`), modelo padrão e configuração de RAG persistidos no PostgreSQL; CRUD autenticado e seed dos contextos iniciais.
- Aceitar `context_id` opcional em chat e documentos, com **fallback seguro para o contexto padrão `erp`**, preservando chamadas antigas.
- **BREAKING**: substituir o Chroma por PostgreSQL + `pgvector` como único backend vetorial; importar os dados existentes de `db_docs` uma única vez e descartar registros órfãos/inválidos, sem leitura dupla após o cutover.
- **BREAKING**: passar a gravar `tags` como array/JSONB consistente em upload, listagem, busca, atualização e contagem (hoje são gravadas como string `"a,b"` e contadas caractere a caractere).
- Persistir histórico de sessões, cache de respostas, registros de documentos e arquivos no PostgreSQL, eliminando estruturas voláteis em memória.
- Implementar chunking com *overlap* e metadados de origem (documento, página, índice do chunk), busca com `k`, filtros por contexto/tags e score de similaridade; paginação em listagens.
- **BREAKING**: `/chat/ask-stream-sse` passa a usar RAG e a persona do contexto (hoje envia a pergunta crua ao Ollama).
- Corrigir falhas e riscos: nomes de variáveis nos uploads, uso de métodos inexistentes do Chroma, IDs de documentos, chamadas síncronas (`requests.post`, `whisper.transcribe`, `time.sleep`) dentro de rotas/geradores `async`, ausência de `timeout`, exposição de `OLLAMA_HOST` no `/health`, path traversal sobrescrevendo `uploaded_files/` e limpeza inconsistente de chunks/arquivos.
- Refatorar `apiERP.py` em módulos (config, schemas, infra, services, routers), mantendo-o como entrypoint compatível, e criar suíte `pytest` de validação.

## Capabilities

### New Capabilities

- `assistant-contexts`: definição, CRUD, seed e seleção de contextos/assistentes com fallback para o contexto padrão.
- `chat-sessions`: chat (completo, streaming e SSE), montagem de prompt por contexto, histórico e cache persistentes por sessão/contexto.
- `knowledge-documents`: ciclo de vida de documentos e arquivos (upload, listagem paginada, busca, atualização, remoção, download, contagem) e padronização de tags.
- `rag-vector-store`: armazenamento pgvector, chunking com metadados, busca filtrada por contexto/tags e migração do Chroma.
- `file-ingestion`: extração de texto de `.txt`/`.docx`/`.doc`/`.pdf` e transcrição de áudio via Whisper, com execução assíncrona segura.
- `api-platform`: autenticação por token, contrato de erros e health check sem exposição de configuração interna.

### Modified Capabilities

Nenhuma (o projeto ainda não possui specs em `openspec/specs/`).

## Impact

- Código: `apiERP.py` (refatoração modular), novos pacotes `app/` e scripts de migração em `scripts/`.
- APIs: todos os endpoints `/chat/*` e `/docs/*` ganham escopo por contexto; novos endpoints `/contexts/*`; mudanças observáveis em `/docs/count`, tags e SSE.
- Dados: novo schema PostgreSQL (contextos, documentos, arquivos, chunks vetoriais, sessões, mensagens, cache) e migração única de `db_docs/` + `uploaded_files/`.
- Dependências: adicionar `pgvector`, `langchain-postgres`, `psycopg[binary]` (e adaptador assíncrono); remover `chromadb`, `langchain-chroma`; `SQLAlchemy==2.0.43` já presente.
- Configuração: novas variáveis de ambiente (ex.: `DATABASE_URL`, `DEFAULT_CONTEXT_ID`, `CHUNK_SIZE`, `CHUNK_OVERLAP`) sem expor valores de `.env`.
- Validação: pytest cobrindo endpoints, isolamento por contexto, migração e não bloqueio do event loop.
