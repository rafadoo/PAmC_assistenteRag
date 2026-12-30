# Design

## Context

Ver `proposal.md` para a motivação. Estado atual observado:

- `app/services/llm.py` envia apenas `model`, `messages` e `stream` ao `/api/chat` do Ollama (host definido por `OLLAMA_HOST`); nenhuma `options` nem `think` é enviada. As medições que estabeleceram o diagnóstico foram feitas **diretamente contra o `/api/chat` do Ollama**, não contra `/chat/ask-stream-sse`: no host configurado em `.env` (`Ollama 0.40.18`, `llama3.2:3b`), um prompt de ~2300 tokens retornou `prompt_eval_count: 2050`, confirmando `num_ctx=2048`; a mesma janela foi observada no Ollama local com `qwen2.5:0.5b`. O endpoint `/chat/ask-stream-sse` da aplicação aparece apenas como alvo de verificação pós-implementação em `tasks.md`.
- `build_prompt` injeta o conteúdo integral de até `retrieval_k` chunks; o contexto `Suporte GNUCASH` tem `k=12` e `chunk_size=6000` (~72.000 caracteres, ~18.000 tokens), com chunks reais de até 5.967 caracteres.
- Modelos `qwen3:30b` ativam `<think>` pelo template padrão (confirmado: `"OK"` gerou 99 tokens, dos quais ~395 caracteres de `thinking`); `_content()` lê somente `message.content`.
- `OllamaClient.stream()` ignora `done_reason`, e `ChatService.stream()` persiste `"".join(collected)` ao sair do `async for`, gravando respostas cortadas ou vazias (ids 28, 30, 36 e 38 em `chat_messages`).
- `frontend/pages/chat.py` exibe apenas `mensagens[-20:]` e, em caso de `ApiError`, limpa apenas o indicador de progresso, deixando o fragmento parcial visível no `placeholder`.
- `get_settings()` usa `@lru_cache` e o `engine` é criado no import: qualquer mudança de `.env` exige reinício conjunto de API e Streamlit (`MANUAL.md`).

## Goals / Non-Goals

**Goals:**
- Garantir que toda resposta persistida e exibida seja completa, ou explicitamente reportada como falha.
- Tornar o orçamento de contexto/geração configurável e compatível com contextos de RAG extensos sem exigir ajuste manual imediato no banco.
- Manter o contrato HTTP atual (inclusive o SSE `data: <json-string>`) e os timeouts existentes.

**Non-Goals:**
- Aumentar `OLLAMA_TIMEOUT_S` ou `API_TIMEOUT_S` (o problema não é timeout HTTP).
- Persistir ou exibir o raciocínio (`message.thinking`) ao usuário.
- Implementar resumo hierárquico de livros ou busca global sobre toda a base.
- Alterar autenticação, esquema do banco ou rotina de backup.

## Decisions

### 1. Orçamento configurável enviado ao Ollama

Adicionar em `app/config.py`:

| Variável | Padrão | Uso |
| --- | --- | --- |
| `OLLAMA_NUM_CTX` | `8192` | `options.num_ctx` enviado em `ask` e `stream` |
| `OLLAMA_NUM_PREDICT` | `2048` | `options.num_predict` (limite de geração) |
| `OLLAMA_THINK` | `false` | campo `think` do `/api/chat`; aceita `true`/`false` |

- **Rationale**: 8192 é um ponto equilibrado entre acomodar prompts RAG longos e o consumo de memória/VRAM no host remoto do Ollama; pode ser elevado por ambiente (ex.: `24576`) sem mudança de código. `think: false` por padrão evita consumir o orçamento com raciocínio que a aplicação descarta; `OLLAMA_THINK=true` permite reativá-lo junto com um `num_ctx` maior.
- **Alternativa considerada**: depender apenas de `OLLAMA_CONTEXT_LENGTH` no servidor Ollama → rejeitada porque a aplicação não controla nem consegue validar a configuração do host remoto.
- **Alternativa considerada**: manter `think` habilitado e somar margem para o raciocínio → rejeitada como padrão pelo custo extra de tokens e pela latência; fica disponível via env.

### 2. Limite de caracteres do prompt recuperado

`build_prompt` passa a receber o orçamento efetivo e incluir trechos apenas até `limite_chars = max(0, (num_ctx - num_predict - 512) * 2.5)` (reserva de 512 tokens para persona/instruções/pergunta e folga de tokenização; 2,5 caracteres/token é estimativa conservadora para português). A persona, a diretriz Markdown e a pergunta nunca são truncadas; apenas trechos recuperados são cortados ou omitidos por último, mantendo a ordem de similaridade. Se nem a persona + instruções + pergunta couberem na reserva, a requisição falha com `AppError(422, ...)` antes de chamar o modelo.

Com os padrões (`8192`, `2048`): orçamento ≈ 14.080 caracteres para trechos — ~2 chunks do `Suporte GNUCASH` ou ~14 chunks de 1000 caracteres. Para usar os 12 chunks de 6000 caracteres integralmente, o administrador deve definir `OLLAMA_NUM_CTX=24576` (ou reduzir `retrieval_k`/`chunk_size` no contexto).

- **Rationale**: evita depender de configuração manual do banco e garante que o prompt nunca estoure a janela configurada, mesmo em contextos com `retrieval_k` alto.
- **Alternativa considerada**: contar tokens exatos via tokenizer/endpoint auxiliar → rejeitada por latência e dependência extra; o `done_reason` atua como rede de segurança.

### 3. Verificação de conclusão na camada do cliente Ollama

- `OllamaClient.ask`: ler `done_reason` e `message.content` do JSON final; se `done_reason != "stop"` (inclui `"length"`, `"unload"`, ausente) ou `content` vazio → `AppError(502, "Resposta incompleta do modelo")`.
- `OllamaClient.stream`: acompanhar o `done_reason` do evento final (`done: true`) e o conteúdo acumulado; ao término do `async for`, aplicar a mesma validação antes de retornar normalmente.
- Como a exceção é lançada dentro do gerador, `ChatService.stream` nunca alcança `_save_history` e `ChatService.ask` nunca alcança `_save_cache`/`_save_history`. Nenhuma linha truncada ou vazia é gravada. `ChatService.stream` fecha a sessão do banco em `finally` para não deixar transações abertas (`idle in transaction`) quando o stream é abortado por erro.
- No `/chat/ask`, o erro é JSON 502 estruturado (`app/errors.py`); nos endpoints de streaming, os cabeçalhos já foram enviados, então a exceção encerra a conexão e o cliente HTTPa recebe erro de transporte traduzido para `ApiError(502, ...)` — sem corpo JSON possível após o início do stream.

### 4. Versionamento do cache e frontend

- Elevar `PROMPT_VERSION` (ex.: `markdown-formatting-v1` → `generation-budget-v1`) para invalidar respostas em cache geradas com o prompt irrestrito anterior.
- `frontend/pages/chat.py`: remover o fatiamento `mensagens[-20:]` (exibir todas as mensagens retornadas) e, no bloco `except ApiError`, chamar `placeholder.empty()` antes de `st.error(exc.detail)` para não deixar o fragmento parcial visível como resposta final.
- A mensagem de erro do provedor permanece genérica, sem expor host, modelo ou detalhes internos (`api-platform`).

## Risks / Trade-offs

- **[Risco] `think: false` reduza a qualidade em modelos de raciocínio** → Mitigação: `OLLAMA_THINK=true` configurável, recomendando `OLLAMA_NUM_CTX` maior; documentar no README.
- **[Risco] `num_ctx=8192` aumente uso de VRAM/RAM no host do Ollama** → Mitigação: valor padrão conservador, configurável por ambiente; medir memória antes de aumentar para 24576 em modelos grandes.
- **[Risco] Limite por caracteres corte trechos relevantes em perguntas amplas** → Mitigação: o corte segue a ordem de similaridade e preserva os trechos mais relevantes; `done_reason` impede resposta cortada silenciosa; documentar a recomendação de ajustar `retrieval_k`/`chunk_size` ou `OLLAMA_NUM_CTX`.
- **[Risco] Respostas já persistidas e cortadas permaneçam no histórico** → Mitigação: não há migração destrutiva; o plano de implantação recomenda iniciar uma "Nova conversa" (nova sessão) após o deploy.
- **[Risco] Streamlit reexecute a página e interrompa um streaming em andamento** → Mitigação: o histórico não recebe resposta parcial; o erro é exibido e o campo permanece utilizável.

## Migration Plan

1. Aplicar as mudanças de backend e frontend no mesmo deploy e reiniciar API e Streamlit juntos (necessário por `get_settings()` com cache e `engine` criado no import).
2. Ajustar `.env` se o host do Ollama tiver memória para um `OLLAMA_NUM_CTX` maior que o padrão, sem alterar segredos nem expor credenciais em logs.
3. Validar com `./venv/bin/pytest -q` (backend e `frontend/tests`) e com uma pergunta longa no contexto `Suporte GNUCASH`, conferindo `done_reason: "stop"`, paridade streaming/histórico e ausência de mensagens vazias/cortadas.
4. Rollback: reverter o deploy de backend + frontend juntos e reiniciar ambos; nenhuma migração de banco foi aplicada.

## Open Questions

Nenhuma decisão pendente que altere especificações, abordagem ou tarefas. A escolha de `OLLAMA_NUM_CTX` definitivo para o host de produção pode ser ajustada por ambiente após medir a memória disponível no servidor Ollama, sem alterar o contrato.
