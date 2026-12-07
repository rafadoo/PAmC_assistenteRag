# Tasks

## 1. Setup, dependências e schema

- [x] 1.1 Criar a estrutura modular (`app/{config,main,schemas}.py`, `app/infra/`, `app/services/`, `app/routers/`, `alembic/`, `scripts/`, `tests/`) e transformar `apiERP.py` em entrypoint fino; verificar que `from apiERP import app` continua funcionando via teste de smoke com `TestClient`.
- [x] 1.2 Atualizar `requirements.txt` com `pgvector`, `psycopg[binary]`, `alembic` e remover `chromadb`/`langchain-chroma`; verificar instalação e imports com `./venv/bin/pip install -r requirements.txt` e `./venv/bin/python -c "import pgvector, psycopg, alembic"`.
- [x] 1.3 Implementar `Settings` em `app/config.py` com `DATABASE_URL`, `API_TOKEN`, `OLLAMA_HOST`, `OLLAMA_MODEL`, `DEFAULT_CONTEXT_ID`, `CHUNK_SIZE`, `CHUNK_OVERLAP`, `MAX_UPLOAD_MB`, `OLLAMA_TIMEOUT_S` e falha rápida quando secrets obrigatórios estiverem ausentes; verificar com teste que configuração inválida aborta a inicialização sem expor valores.
- [x] 1.4 Criar a revisão inicial do Alembic com as tabelas `contexts`, `documents`, `document_chunks`, `chat_sessions`, `chat_messages`, `response_cache`, `migration_records`, extensão `pgvector`, coluna `vector(768)` e índices HNSW/BTree/GIN; verificar `alembic upgrade head` contra PostgreSQL de teste e conferir tabelas e índices via SQL.

## 2. Contextos de assistente

- [x] 2.1 Implementar modelo/repositório de contextos e seed idempotente de `erp`, `specs-sdd`, `estudos`, `suporte`, `audio-reunioes`; verificar com teste que duas execuções do seed não duplicam registros e preservam personalizações.
- [x] 2.2 Implementar `/contexts` (criar, listar, consultar, atualizar, remover logicamente) com slug único, 409 em duplicata, 404 em contexto inativo e proteção do contexto padrão; verificar com `TestClient` cobrindo todos esses casos e o fallback quando `context_id` é omitido.

## 3. Base de conhecimento e RAG

- [x] 3.1 Implementar `VectorRepository` com chunking (`CHUNK_SIZE`/`CHUNK_OVERLAP`), embeddings `nomic-embed-text`, validação de dimensão 768, escrita de chunks com metadados e busca `ORDER BY embedding <=> :query` com filtro obrigatório de contexto, filtro opcional de tags, `k` e score; verificar com testes de integração (ou fakes) que chunks have overlap, score ordenado e nenhum resultado cruza contextos.
- [x] 3.2 Implementar serviço e modelos de documento com `doc_id` consistente, tags normalizadas (aparar, remover vazias/duplicatas) e uploads textual e múltiplo associados ao contexto; verificar com testes que o `doc_id` retornado funciona em busca/atualização/remoção e que tags são gravadas como lista.
- [x] 3.3 Implementar upload de arquivo com nome sanitizado, whitelist de extensões, limite `MAX_UPLOAD_MB`, gravação em `UPLOAD_DIR` e extração `.txt`/`.docx`/`.doc`/`.pdf` fora do event loop; verificar com testes usando arquivos temporários reais e um filename `../../etc/passwd` rejeitado com 400.
- [x] 3.4 Implementar transcrição `.mp3`/`.wav`/`.m4a` via Whisper com carregamento lazy, semáforo e limpeza de temporários em `finally`; verificar com teste mockado que o texto transcrito é indexado e que nenhum arquivo temporário permanece após sucesso e falha.
- [x] 3.5 Implementar routers `/docs` completos (`upload`, `upload-multiple`, `upload-file`, `list` paginado, `search` com score, `update`, `delete`, alias `delete /docs/file/{id}`, `download`, `count`) com isolamento por contexto e limpeza atômica de chunks/arquivo; verificar com `TestClient` cobrindo filtros, paginação, 404/409, contagem por tag e download íntegro.

## 4. Chat com múltiplos assistentes

- [x] 4.1 Implementar cliente LLM com `httpx.AsyncClient`, timeout configurável, montagem do `system_prompt` do contexto e RAG restrito ao contexto; verificar com teste usando `MockTransport` que o prompt contém a persona e apenas trechos do contexto.
- [x] 4.2 Implementar persistência de histórico (`session_id` + `context_id`) e cache com chave contendo pergunta normalizada, modelo e `corpus_version`; verificar com testes que o histórico sobrevive a reinício da app, não vaza entre contextos e que mutação documental invalida a resposta em cache.
- [x] 4.3 Implementar `/chat/ask`, `/chat/ask-stream`, `/chat/ask-stream-sse` e `/chat/history/{session_id}` com corpo de resposta retrocompatível, SSE no formato `data: ...\n\n` e registro de histórico ao final do streaming; verificar com `TestClient` e Ollama mockado, incluindo teste de que uma requisição paralela é atendida durante o streaming.

## 5. Contrato transversal da API

- [x] 5.1 Aplicar autenticação Bearer global em `/chat`, `/docs` e `/contexts`, substituindo 403 por 401 para token ausente/inválido e mantendo `/health` público; verificar com testes que rotas protegidas retornam 401 e que a inicialização falha sem `API_TOKEN`.
- [x] 5.2 Implementar handlers globais de exceção com JSON `{detail}` e códigos 400/401/404/409/413/422/502/504, além de `/health` sem `OLLAMA_HOST`, sem string de conexão e com status do banco; verificar com testes que nenhuma resposta contém endereços internos, tokens ou stack trace.

## 6. Migração do Chroma e cutover

- [x] 6.1 Implementar `scripts/migrate_chroma_to_pg.py` lendo `db_docs`, normalizando tags, ignorando conteúdo vazio/`file_path` inexistente, re-gerando embeddings, gravando `migration_records` e produzindo relatório de importados/ignorados; verificar executando o script sobre uma cópia do `db_docs` atual (1 registro inválido) e repetindo a execução para confirmar idempotência.
- [x] 6.2 Realizar o cutover removendo imports de Chroma do runtime e confirmando que a app inicia sem `db_docs/`, mantendo o diretório como backup e registrando o procedimento de rollback; verificar com teste de importação/startup e revisão do `requirements.txt`.

## 7. Validação final

- [x] 7.1 Executar a suíte completa com `./venv/bin/python -m pytest -q` (integração pulada quando `TEST_DATABASE_URL` não estiver definida) e corrigir regressões até todos os testes passarem; verificar saída final verde.
- [x] 7.2 Rodar `openspec validate multi-context-assistants-pgvector --strict` e conferir que proposal, specs, design e tasks estão coerentes; verificar que o comando termina sem erros.
- [x] 7.3 Validar manualmente o fluxo ponta a ponta com a API em execução: criar contexto, upload de texto/arquivo, `/docs/list`, `/docs/count`, `/chat/ask`, `/chat/ask-stream-sse` e `/chat/history/{session_id}`; verificar isolamento entre `erp` e `specs-sdd` e que nenhum endpoint retorna 500.

## Workflow follow-up

- Após a revisão e aprovação, arquivar este change com o workflow de archive do OpenSpec.
- Verificar o resultado arquivado (specs mescladas e change fora da lista de changes ativos).
