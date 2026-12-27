# Design

## Context

Auditoria de `frontend/` e dos routers da API encontrou:

1. **Perda de conteúdo/Markdown no SSE**: `app/routers/chat.py` emite `data: {token}\n\n` e `frontend/api_client.py` descarta linhas sem prefixo `data:`. Tokens com `\n` (comuns em títulos, listas e parágrafos) são truncados no frontend; o texto persistido no banco permanece íntegro, o que gera divergência entre streaming e histórico.
2. **Cursor dentro do Markdown**: `frontend/pages/chat.py` anexa `"▌"` ao `placeholder.markdown`, quebrando a renderização parcial e grudando em blocos/inline code.
3. **Prompt sem diretriz de formato**: `build_prompt` não pede Markdown estruturado nem envia `title`/`source_page` dos trechos.
4. **Contrato de edição de contexto**: `frontend/pages/contexts.py` envia `"model": ""` quando o campo é limpo, enquanto a criação envia `None`; a API grava string vazia.
5. **Estados e validação do frontend**: clique em "Enviar arquivo" sem arquivo não dá feedback; `search_go` em `session_state` é sempre verdadeiro após o primeiro clique, exibindo "sem resultados" indevidamente; `session_id`/`user_id` com espaços são enviados como identificadores válidos; `chat_mensagens` é estado morto.
6. **Chamadas redundantes**: o Streamlit reexecuta todas as abas a cada rerun, então `list_docs` e `count` rodam mesmo quando o usuário está em "Enviar" ou "Buscar"; `list_contexts` e `history` rodam em todo rerun do chat.

## Goals / Non-Goals

**Goals:**
- Preservar integralmente o texto Markdown do modelo do Ollama até a tela, com streaming e histórico idênticos.
- Alinhar o frontend ao contrato real da API (modelo vazio, identificadores, estados e erros).
- Reduzir chamadas HTTP desnecessárias e melhorar o feedback ao usuário.

**Non-Goals:**
- Reescrever o frontend em outra biblioteca ou migrar a API para outro framework.
- Implementar resumo hierárquico de documentos longos ou análise global de livros.
- Alterar autenticação, papéis de banco ou rotina de backup.

## Decisions

### 1. Codificar tokens como JSON string no SSE

`/chat/ask-stream-sse` passa a emitir `data: <json.dumps(token, ensure_ascii=False)>\n\n` e `ApiClient.ask_stream` decodifica com `json.loads(line[6:])`. `/chat/ask-stream` passa a declarar `text/markdown; charset=utf-8`.

- **Alternativa considerada**: escapar `\n` literalmente no texto do evento. Rejeitada por ambiguidade com `\n` pertencente ao conteúdo e por não resolver aspas/Unicode de forma robusta.
- **Alternativa considerada**: trocar o frontend para `/chat/ask-stream` (`text/plain`). Rejeitada por abandonar o contrato SSE e exigir mudança de endpoint já coberto por testes.
- **Trade-off**: mudança **BREAKING** para consumidores externos do SSE; frontend e backend devem ser implantados juntos e o formato documentado no README.

### 2. Diretriz Markdown e versionamento do prompt

`build_prompt` passa a incluir uma constante de diretriz de formatação Markdown e a identificação de origem (`title` e `source_page` quando presentes) para cada trecho. Uma constante `PROMPT_VERSION` entra na composição de `_cache_key` em `ChatService`, invalidando respostas antigas sem alterar `corpus_version` nem migrations.

- **Alternativa considerada**: incrementar `corpus_version` dos contextos existentes. Rejeitada porque `corpus_version` representa mutação documental, não mudança de prompt.

### 3. Renderização no Streamlit

Remover `"▌"` do texto passado a `st.markdown`. Durante o streaming, exibir o texto acumulado via `placeholder.markdown(texto)` e o indicador de progresso fora do Markdown (`st.caption("Gerando resposta…")` ou `st.status`), chamando `st.rerun()` ao concluir para que a página carregue o histórico persistido e garanta paridade com a resposta exibida.

### 4. Alinhamento de contrato e redução de chamadas

- `frontend/pages/contexts.py`: enviar `"model": edit_model.strip() or None` e normalizar `name`/`system_prompt` no payload de edição.
- `frontend/pages/chat.py`: normalizar `session_id`/`user_id` com `.strip() or padrão`; remover `chat_mensagens` não utilizado.
- `frontend/pages/documents.py`: avisar quando "Enviar arquivo" for acionado sem `uploaded`; manter estado explícito de busca (`busca_executada` / resultados) limpo ao trocar contexto/consulta/tags; consultar `list_docs` e `count` somente sob demanda (carga inicial, "Atualizar listagem", mudança de página/filtros/contexto), não em todo rerun das demais abas.
- `frontend/api_client.py`: manter `_handle` e `_headers` centralizados; atualizar `ask_stream` para decodificar JSON; alinhar `API_TIMEOUT_S` com `OLLAMA_TIMEOUT_S` no README.

## Risks / Trade-offs

- **[Risco] Clientes externos que consomem `/chat/ask-stream-sse` esperam `data: <texto>` e quebram com JSON** → Mitigação: documentar o novo formato e implantar backend + frontend no mesmo deploy; se necessário, expor versão do contrato em cabeçalho no futuro.
- **[Risco] `st.rerun()` após streaming dispara novas chamadas de `list_contexts`/`history`** → Mitigação: como `list_docs`/`count` deixam de rodar em todo rerun e `health` já é cacheado por 30 s, o acréscimo é limitado a duas chamadas leves.
- **[Risco] `st.status` pode não existir na versão de Streamlit instalada** → Mitigação: usar `st.caption`, já utilizado no projeto, como indicador separado.

## Migration Plan

1. Aplicar mudanças de backend e frontend no mesmo deploy (formato SSE e cliente são acoplados).
2. Atualizar `README.md` com o formato SSE, `text/markdown` e a relação `API_TIMEOUT_S > OLLAMA_TIMEOUT_S`.
3. Executar `./venv/bin/pytest -q` (backend e `frontend/tests`) e validar manualmente no Streamlit uma resposta com título, lista, negrito e bloco de código, conferindo paridade com o histórico após recarregar.
4. Cache de respostas é invalidado automaticamente pela nova `PROMPT_VERSION`; nenhuma migração de banco é necessária.
5. Rollback: reverter backend e frontend juntos e reiniciar API e Streamlit.
