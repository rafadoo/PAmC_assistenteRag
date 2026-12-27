# Design

## Context

O modelo efetivo enviado ao Ollama hoje é escolhido em `ChatService._prepare` (`req.model or context.model or self.settings.ollama_model`). O frontend Streamlit (`frontend/pages/chat.py`) não envia `model` no payload de `/chat/ask-stream-sse`, e `seed_contexts` grava `"llamaText:latest"` hardcoded em todos os cinco contextos iniciais, persistindo esse valor no banco. Assim, `settings.ollama_model` (carregado de `.env` via `pydantic-settings`) nunca é alcançado no fluxo padrão, enquanto `/health` reporta `settings.ollama_model`, criando uma divergência entre o modelo anunciado e o modelo usado.

Além disso, `get_settings()` é decorado com `@lru_cache(maxsize=1)` e `app/main.py` executa `settings = get_settings()` no import do módulo, portanto alterações em `.env` só entram em vigor após reiniciar o processo do servidor.

## Goals / Non-Goals

**Goals:**
- Fazer `OLLAMA_MODEL` do `.env` ser o modelo padrão efetivo em `/chat/ask`, `/chat/ask-stream` e `/chat/ask-stream-sse`, sem exigir alteração no frontend nem no banco de dados.
- Eliminar o valor de modelo hardcoded do seed de contextos iniciais.
- Manter `/health` coerente com o modelo padrão realmente aplicado.

**Non-Goals:**
- Alterar os schemas de requisição/resposta ou o contrato HTTP da API.
- Implementar recarga dinâmica de `.env` sem reinício do processo.
- Remover o campo `model` por contexto nem a edição desse campo na UI do Streamlit.
- Migrar ou apagar registros já existentes de contextos ou de cache de respostas.

## Decisions

### 1. Inverter a precedência em `ChatService._prepare`

Trocar a resolução para `req.model or self.settings.ollama_model or context.model`. A ordem resultante é: exceção explícita da requisição → configuração de ambiente → valor persistido no contexto como fallback.

- **Alternativa considerada**: manter `req.model > context.model > .env` e sincronizar o `model` dos contextos no banco a cada troca de `.env`. Rejeitada porque exige intervenção manual ou rotina de sincronização sempre que o operador mudar o modelo, justamente o incômodo relatado.
- **Alternativa considerada**: fazer o frontend enviar `model` lido do ambiente. Rejeitada porque duplica a fonte de configuração entre backend e frontend e não corrige a raiz para outros clientes da API.

O cache persistente de respostas (`ResponseCache`) já compõe sua chave com o nome do modelo (`_cache_key`), então a mudança de `OLLAMA_MODEL` produz uma chave nova sem necessidade de limpeza ou invalidação explícita.

### 2. Seed de contextos sem modelo fixo

Remover `"model": "llamaText:latest"` de `DEFAULT_CONTEXTS` e usar `str(spec.get("model") or settings.ollama_model)` ao instanciar `Context` em `seed_contexts`. A idempotência do seed é preservada: contextos já existentes não são sobrescrevidos. Com a decisão 1, bancos antigos passam a usar o `.env` imediatamente sem migração, e bancos novos nascem coerentes com o ambiente.

### 3. Manter configuração carregada no startup

Não alterar `get_settings()` nem o import-time de `app/main.py`. O `.env` é configuração de implantação, não configuração mutável em tempo de execução; recarregar a cada requisição introduziria variabilidade imprevisível e custo adicional. O requisito operacional de reiniciar o `uvicorn` após editar `.env` será documentado e validado via `/health`.

## Risks / Trade-offs

- **[Trade-off] Modelo customizado por contexto deixa de ser o padrão efetivo**: contexts com `model` definido na UI só voltam a ser usados quando `OLLAMA_MODEL` não estiver configurado ou quando o cliente enviar `model` no payload. Esta é a semântica escolhida explicitamente para que o `.env` seja a fonte de verdade.
- **[Risco] Operador alterar `.env` sem reiniciar o servidor e concluir que o bug persiste** → Mitigação: documentar o reinício obrigatório e conferir `default_model` em `/health` após reiniciar.
- **[Risco] Exibição do campo "Modelo" na UI de contextos divergir do modelo efetivo em bancos antigos** → Mitigação: o valor do `.env` prevalece no envio ao Ollama; a atualização do campo persistido é opcional e pode ser feita via edição do contexto na própria UI quando se desejar alinhar a exibição.

## Migration Plan

1. Aplicar as alterações de código e executar `./venv/bin/pytest`.
2. Reiniciar o servidor (`uvicorn apiERP:app --host 0.0.0.0 --port 8000`) após configurar `OLLAMA_MODEL` no `.env`.
3. Validar `GET /health` (`default_model` igual a `OLLAMA_MODEL`) e o payload enviado ao Ollama em uma requisição a `/chat/ask-stream-sse` ou `/chat/ask`.
4. Opcional: alinhar o campo "Modelo" dos contextos existentes na UI apenas para coerência de exibição.
5. Rollback: reverter as alterações de `app/services/chat.py` e `app/services/contexts.py` e reiniciar o servidor; nenhuma migração de banco foi aplicada.
