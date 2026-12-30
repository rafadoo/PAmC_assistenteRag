# Proposal

## Why

Algumas respostas do chat estão sendo cortadas no meio da frase ou gravadas vazias no histórico (`chat_messages` ids 28, 30, 36 e 38). A causa não é o transporte SSE nem o timeout HTTP: o `OllamaClient` não envia `options` ao `/api/chat` do Ollama (host definido por `OLLAMA_HOST`), então vale o `num_ctx=2048` padrão do servidor Ollama — confirmado por chamada direta a esse `/api/chat` com um prompt de ~2300 tokens, que retornou `prompt_eval_count=2050` —, enquanto `build_prompt` injeta até `retrieval_k * chunk_size` caracteres — no contexto `Suporte GNUCASH`, `k=12` e `chunk_size=6000` produzem ~72.000 caracteres (~18.000 tokens). Modelos `qwen3:30b` ainda consomem parte essa janela com `<think>`, que o cliente descarta, e nem `done_reason` é verificado: o conteúdo incompleto é persistido e exibido como resposta completa. Aumentar apenas o timeout HTTP não altera a janela de geração.

## What Changes

- Enviar `options` explícitas (`num_ctx`, `num_predict`) e controle de `think` ao `/api/chat` do Ollama (chamada feita por `OllamaClient.ask` e `OllamaClient.stream`), configuráveis por variáveis de ambiente, dimensionando a janela para acomodar o prompt RAG mais a resposta.
- Limitar o tamanho total do prompt montado por `build_prompt` ao orçamento configurado, respeitando `retrieval_k`/`chunk_size` do contexto sem deixar a requisição estourar a janela do modelo.
- Inspecionar `done_reason`, `prompt_eval_count` e `message.thinking` no cliente Ollama; quando a geração terminar por limite (`length`) ou produzir conteúdo vazio, abortar com erro estruturado 502 e **não** persistir histórico nem cache com resposta truncada.
- Nas rotas de streaming, propagar a falha de conclusão ao cliente sem gravar resposta parcial no histórico, mantendo o contrato SSE atual (`data: <json-string>`).
- Remover o corte fixo de `mensagens[-20:]` na tela de chat do Streamlit (ou torná-lo configurável), para que mensagens antigas não desapareçam da conversa visível.
- Documentar a relação entre `OLLAMA_NUM_CTX`, `retrieval_k`/`chunk_size` e o consumo de memória no host do Ollama.

## Capabilities

### New Capabilities
- `llm-generation-budget`: configuração e aplicação do orçamento de contexto/geração do Ollama (`num_ctx`, `num_predict`, `think`), limitação do prompt RAG e detecção de conclusão incompleta (`done_reason: length`).

### Modified Capabilities
- `chat-sessions`: respostas incompletas ou vazias não são persistidas no histórico nem no cache, e falhas de conclusão no streaming são reportadas ao cliente.
- `web-chat`: histórico visível não é limitado a uma janela fixa de 20 mensagens.

## Impact

- Backend: `app/config.py`, `app/services/llm.py`, `app/services/chat.py`, `app/routers/chat.py`, `app/schemas.py` (se necessário para sinalizar conclusão), `README.md` e `MANUAL.md`.
- Frontend: `frontend/pages/chat.py` (exibição do histórico e tratamento de erro de streaming).
- Configuração: novas variáveis opcionais `OLLAMA_NUM_CTX`, `OLLAMA_NUM_PREDICT` e `OLLAMA_THINK`, sem expor segredos; `OLLAMA_TIMEOUT_S`/`API_TIMEOUT_S` permanecem como estão.
- Contrato HTTP: mantém-se compatível; falhas de geração usam o erro estruturado 502 já previsto em `api-platform` em `/chat/ask`, e encerram o stream com erro equivalente a 502 nos endpoints de streaming (não há corpo JSON após os cabeçalhos do stream). Não há mudança BREAKING no SSE.
- Dados: contexto `Suporte GNUCASH` (`retrieval_k=12`, `chunk_size=6000`) precisa ser revisado ou atendido por um `num_ctx` compatível; nenhuma migração destrutiva é necessária.
- Testes a executar: `./venv/bin/pytest -q` (backend e `frontend/tests`), mais validação manual com pergunta longa em `Suporte GNUCASH` verificando `done_reason`, paridade streaming/histórico e ausência de mensagens cortadas/vazias.
