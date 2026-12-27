# Tasks

## 1. Precedência do modelo nas interações de chat

- [x] 1.1 Alterar `ChatService._prepare` em `app/services/chat.py` para resolver `model = req.model or self.settings.ollama_model or context.model`, mantendo o modelo no `_cache_key`; verificar que `/chat/ask`, `/chat/ask-stream` e `/chat/ask-stream-sse` compartilham essa resolução.
- [x] 1.2 Registrar os modelos recebidos em `FakeLLM` (`tests/conftest.py`) e adicionar testes em `tests/test_chat.py` cobrindo: `.env` (`llama3` nos testes) prevalece sobre `context.model` (`llamaText:latest`) nos três endpoints, `model` explícito no payload prevalece sobre `.env`, e `/health` reporta o mesmo `default_model` usado na requisição sem `model`; validar com `./venv/bin/pytest tests/test_chat.py`.

## 2. Seed de contextos alinhado ao ambiente

- [x] 2.1 Remover `"model": "llamaText:latest"` de `DEFAULT_CONTEXTS` e usar `settings.ollama_model` ao criar `Context` em `seed_contexts` (`app/services/contexts.py`), preservando a idempotência e as personalizações existentes.
- [x] 2.2 Adicionar teste em `tests/test_contexts.py` verificando que `seed_contexts` com `settings.ollama_model` customizado cria os cinco contextos iniciais com esse modelo e que uma segunda execução não duplica nem sobrescreve personalizações; validar com `./venv/bin/pytest tests/test_contexts.py`.

## 3. Documentação operacional e validação integrada

- [x] 3.1 Atualizar `README.md` (tabela de variáveis e descrição de contextos) para registrar que `OLLAMA_MODEL` é o padrão efetivo com precedência sobre o `model` persistido no contexto, que `model` na requisição é exceção explícita e que alterar `.env` exige reiniciar o servidor; verificar que o texto reflete `/health` e o comportamento testado.
- [x] 3.2 Executar `./venv/bin/pytest` completo e validar manualmente após reiniciar `uvicorn apiERP:app --host 0.0.0.0 --port 8000` com `OLLAMA_MODEL` alterado: conferir `GET /health` (`default_model`) e o `model` recebido pelo Ollama ao enviar uma pergunta pelo Streamlit ou `POST /chat/ask-stream-sse`.

## Workflow follow-up

- Aguardar aprovação da especificação antes de iniciar a implementação via `openspec apply`.
- Arquivar a change após a revisão e a validação dos critérios de aceite.
