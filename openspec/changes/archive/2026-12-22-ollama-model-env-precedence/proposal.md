# Proposal

## Why

Alterar `OLLAMA_MODEL` no `.env` não surte efeito nas respostas do chat nem no streaming do frontend Streamlit: o frontend não envia `model` no payload e a resolução atual (`req.model or context.model or settings.ollama_model`) faz o `context.model` gravado no banco pelo seed (`llamaText:latest`, fixo no código) vencer sempre a configuração do `.env`. O `/health` agrava o diagnóstico ao exibir `settings.ollama_model`, sugerindo que a configuração foi aplicada quando o Ollama continua recebendo outro modelo.

## What Changes

- Inverter a precedência de seleção do modelo para `req.model > OLLAMA_MODEL (.env) > context.model` em `/chat/ask`, `/chat/ask-stream` e `/chat/ask-stream-sse`, fazendo do `.env` a fonte padrão efetiva para todos os contextos sem exigir alteração no banco ou no frontend.
- Remover o valor hardcoded `llamaText:latest` do seed de contextos iniciais, passando a usar `settings.ollama_model` na criação de contextos novos.
- Preservar `req.model` como exceção explícita por requisição e manter `context.model` como fallback quando `OLLAMA_MODEL` não estiver configurado.
- Registrar no design a exigência de reiniciar o processo após alterar `.env`, pois `get_settings()` usa cache em memória (`lru_cache`) e é carregado no import da aplicação.
- Adicionar testes de regressão que validem a precedência e o seed.

## Capabilities

### New Capabilities

- `model-selection`: regra de precedência e resolução do modelo efetivo enviado ao Ollama nas interações de chat e streaming.

### Modified Capabilities

- `assistant-contexts`: o seed de contextos iniciais deixa de fixar `llamaText:latest` e passa a herdar `OLLAMA_MODEL` do ambiente.

## Impact

- Código: `app/services/chat.py` (`_prepare`), `app/services/contexts.py` (`DEFAULT_CONTEXTS`, `seed_contexts`).
- Contrato externo: sem mudança de schema; porém, contextos já persistidos com `model` próprio deixam de definir o modelo padrão quando a requisição não informa `model` (passam a usar o `.env`).
- Cache de respostas: a chave já inclui o nome do modelo, portanto trocar `OLLAMA_MODEL` invalida automaticamente respostas em cache para o novo modelo.
- API e UI: `/health` passa a refletir fielmente o modelo padrão usado pelo chat; o campo "Modelo" na UI de contextos passa a atuar como fallback/exceção herdada, não como padrão dominante.
- Operação: `.env` alterado exige reinício do servidor (`uvicorn`) para surtir efeito.
- Testes: `tests/` (regressão de precedência e seed) + validação com `./venv/bin/pytest`.
