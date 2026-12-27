# Design

## Context

O frontend Streamlit entrega chat, documentos e contextos, mas tem problemas observados: `frontend/api_client.py` remove espaços dos tokens SSE com `.strip()`, produzindo respostas coladas; o chat usa `text_input` + botão, sem “Nova conversa”; uploads não mostram progresso; listagens e contextos são apresentados de forma crua. O timeout do cliente já foi elevado para 300 s, mas ainda está fixo em código. Os testes usam `AppTest.from_function` e `AppTest.from_file`. Veja `proposal.md` para a motivação e `specs/` para o contrato.

## Goals / Non-Goals

**Goals:**
- Corrigir o espaçamento da resposta em streaming.
- Tornar o chat mais natural e permitir reiniciar a conversa sem apagar histórico persistido.
- Dar feedback visual a operações demoradas e configurar o timeout por ambiente.
- Melhorar a leitura de listagens, buscas e contextos.
- Manter compatibilidade com os testes e com o comando documentado de inicialização.

**Non-Goals:**
- Alterar o backend, endpoints, specs de API ou schema.
- Trocar o framework do frontend.
- Implementar login com usuário/senha ou autorização por contexto.
- Migrar a navegação para `st.navigation` nesta change.

## Decisions

### 1. Parser SSE preservando espaços

Em `ApiClient.ask_stream`, remover apenas o prefixo `data: ` e o retorno de carro final, mantendo o restante do token exatamente como veio do modelo. Linhas vazias são ignoradas.

- **Rationale**: os tokens do Ollama já contêm os espaços que devem separar as palavras; `.strip()` destruía essa informação.
- **Alternatives**: inserir espaço entre todos os tokens (rejeitado: criaria espaços duplicados); mudar o backend SSE (rejeitado: contrato já correto).

### 2. Renderização do chat

Usar um placeholder atualizado com o texto acumulado e um cursor visual durante o streaming, em vez de `st.write_stream`.

- **Rationale**: evita reconstruir vários elementos na tela e dá feedback contínuo; o texto final permanece legível com os espaços preservados.
- **Alternatives**: manter `st.write_stream` (rejeitado: menos controle sobre o cursor e sobre falhas parciais).
- Mensagens passam a usar `st.chat_message`, com `st.chat_input` para envio.

### 3. Nova conversa

O botão “Nova conversa” altera apenas o identificador de sessão no estado da interface e limpa a conversa exibida. O histórico no backend permanece intacto e continua acessível pelo identificador anterior.

- **Rationale**: atende à expectativa de “começar de novo” sem destruir dados.
- **Alternatives**: apagar histórico via API (rejeitado: não existe endpoint para isso e seria destrutivo).

### 4. Upload e timeout

Envolver o envio em `st.spinner`, exibir `st.toast` ao concluir e ler `API_TIMEOUT_S` (padrão `300`) na construção do `ApiClient`.

- **Rationale**: o timeout de 300 s já corrigiu o `ReadTimeout`, mas ficar configurável evita novo código para ajustes futuros.
- **Alternatives**: manter valor fixo (rejeitado: falta flexibilidade); barra de progresso real (rejeitada: a API não transmite progresso de processamento).

### 5. Documentos e contextos

- Documentos: `st.dataframe` com paginação, tags e origem; resultados de busca com score formatado; remoção com confirmação explícita.
- Contextos: cartões com slug, nome, modelo, situação e trecho da persona; formulários validam campos obrigatórios e `chunk_overlap < chunk_size` antes da chamada.
- **Alternatives**: manter expanders/listas simples (rejeitado: baixa legibilidade); usar `st.dialog` (avaliar disponibilidade; se indisponível, manter confirmação por checkbox).

### 6. Shell e navegação

Manter a navegação por `st.radio` na barra lateral para preservar os testes `AppTest.from_function`. Acrescentar: status do API obtido por um método `health()` no cliente, tooltips/captions em português e mensagens de erro consistentes.

- **Rationale**: `st.navigation` exigiria reestruturar as páginas e os testes.
- **Alternatives**: `st.navigation` (adiado).

### 7. Testes

- Teste de regressão com tokens contendo espaços, afirmando `"O tema do livro"`.
- Testes `AppTest` para “Nova conversa”, spinner/toast e validação de formulário.
- Manter `AppTest.from_file` para garantir a inicialização pelo comando documentado.

## Risks / Trade-offs

- [Preservar espaços pode gerar espaços duplicados] → confiar nos tokens do modelo; normalizar apenas no texto final se necessário.
- [Placeholder com cursor pode piscar] → atualizar um único elemento por token.
- [Toast não é inspecionável em AppTest] → verificar efeitos colaterais (chamadas e estado) nos testes.
- [Health check a cada rerun] → cachear por um curto período no estado da interface.
- [Mudança para `st.chat_input`] → ajustar testes existentes que usam `text_input("Pergunta")`.

## Migration Plan

Não há migração de dados nem mudança de schema. A atualização é substituída com a próxima versão do frontend.

## Open Questions

Nenhuma.
