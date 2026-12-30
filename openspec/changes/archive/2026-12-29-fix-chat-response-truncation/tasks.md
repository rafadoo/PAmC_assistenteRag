# Tasks

## 1. Configuração e orçamento do prompt

- [x] 1.1 Adicionar `ollama_num_ctx` (padrão `8192`), `ollama_num_predict` (padrão `2048`) e `ollama_think` (padrão `false`) em `app/config.py`, com validação de valores positivos e leitura por `OLLAMA_NUM_CTX`, `OLLAMA_NUM_PREDICT`, `OLLAMA_THINK`; verificar com teste em `tests/test_api_platform.py` que os padrões e sobrescritas de ambiente são carregados.
- [x] 1.2 Limitar os trechos incluídos por `build_prompt` em `app/services/llm.py` ao orçamento `(num_ctx - num_predict - 512) * 2.5` caracteres, preservando persona, diretriz Markdown e pergunta, rejeitando com `AppError(422)` quando a base não couber, e elevar `PROMPT_VERSION` para invalidar cache antigo; verificar com testes em `tests/test_chat.py` para contexto com `retrieval_k=12`/`chunk_size=6000` e para orçamento insuficiente.

## 2. Cliente Ollama e integridade da resposta

- [x] 2.1 Enviar `options: {"num_ctx", "num_predict"}` e `think` no payload de `/api/chat` em `OllamaClient.ask` e `OllamaClient.stream`; verificar com `httpx.MockTransport` em `tests/test_chat.py` que ambos os caminhos enviam os valores configurados.
- [x] 2.2 Validar `done_reason == "stop"` e conteúdo não vazio em `ask` e ao final de `stream`, lançando `AppError(502, "Resposta incompleta do modelo")` para `length` ou conteúdo vazio (inclusive quando só houve `message.thinking`); verificar com testes de `/chat/ask` (JSON 502), `/chat/ask-stream` e `/chat/ask-stream-sse` (stream encerrado com erro traduzido pelo cliente, sem corpo JSON após os cabeçalhos) que `chat_messages` e `response_cache` não recebem texto parcial ou vazio.

## 3. Frontend Streamlit

- [x] 3.1 Remover o corte `mensagens[-20:]` em `frontend/pages/chat.py` e limpar o `placeholder` antes de `st.error` quando `ApiClient.ask_stream` falhar; verificar em `frontend/tests/test_chat.py` que um histórico com mais de 20 mensagens é exibido integralmente e que uma falha após tokens parciais não deixa o fragmento visível como resposta concluída.

## 4. Documentação e validação integrada

- [x] 4.1 Documentar `OLLAMA_NUM_CTX`, `OLLAMA_NUM_PREDICT`, `OLLAMA_THINK`, o limite do prompt RAG e a necessidade de reiniciar API e Streamlit juntos em `README.md` e `MANUAL.md`, sem expor segredos; verificar que os comandos e variáveis documentados correspondem à implementação.
- [x] 4.2 Executar `./venv/bin/pytest -q` (backend e `frontend/tests`) e validar manualmente uma pergunta longa no contexto `Suporte GNUCASH`, conferindo `done_reason: "stop"`, paridade entre streaming e histórico e ausência de mensagens cortadas ou vazias em `chat_messages`.

## Workflow follow-up

- Aguardar aprovação explícita da especificação antes de iniciar a implementação.
- Após a implementação e validação, arquivar a change quando os critérios de aceite forem confirmados.
