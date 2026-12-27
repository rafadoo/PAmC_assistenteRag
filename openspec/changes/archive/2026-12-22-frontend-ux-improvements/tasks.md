# Tasks

## 1. Streaming e chat

- [x] 1.1 Corrigir `ApiClient.ask_stream` para remover apenas o prefixo `data: ` e o `\r` final, preservando os espaços dos tokens e ignorando linhas vazias; verificar teste com tokens `" O"`, `"tema"`, `" do"`, `" livro"` resultando em `"O tema do livro"`.
- [x] 1.2 Substituir o campo de pergunta por `st.chat_input`, exibir mensagens com `st.chat_message` e renderizar o streaming em um placeholder com cursor; verificar com `AppTest` que usuário e assistente aparecem na ordem e que o texto final contém `"O tema do livro"`.
- [x] 1.3 Adicionar a ação “Nova conversa”, limpando apenas a conversa exibida e gerando novo identificador de sessão; verificar que o histórico da API permanece acessível pelo identificador anterior.
- [x] 1.4 Exibir falhas de streaming com mensagem legível e manter o campo de envio disponível; verificar com `AppTest` que não há rastro de execução na tela.

## 2. Timeout e shell

- [x] 2.1 Ler `API_TIMEOUT_S` na construção do `ApiClient`, com padrão de 300 segundos; verificar com teste que o valor configurado é aplicado e que a ausência da variável usa o padrão.
- [x] 2.2 Adicionar `ApiClient.health()` e exibir status da API, modelo e contexto padrão na barra lateral sem segredos; verificar com `AppTest` os estados disponível e indisponível.
- [x] 2.3 Padronizar `st.spinner`/`st.toast` e textos em português nas ações demoradas; verificar que as mensagens não contêm detalhes internos.

## 3. Documentos

- [x] 3.1 Mostrar indicador de processamento durante upload e aviso de conclusão com o `doc_id`; verificar com mocks que o estado e as chamadas são atualizados ao enviar texto e arquivo.
- [x] 3.2 Apresentar documentos em tabela com paginação, tags e origem, e resultados de busca com score formatado e trecho; verificar com `AppTest` a listagem, o filtro e o estado vazio.
- [x] 3.3 Tornar a confirmação de remoção explícita e preservar o documento quando cancelada; verificar com `AppTest` os caminhos de confirmação e cancelamento.

## 4. Contextos

- [x] 4.1 Exibir contextos em cartões com slug, nome, modelo, situação e trecho da persona; verificar com `AppTest` que todas as informações aparecem.
- [x] 4.2 Validar campos obrigatórios e `chunk_overlap < chunk_size` antes de chamar a API; verificar com `AppTest` que os avisos aparecem e que nenhuma requisição é enviada nos casos inválidos.

## 5. Documentação e validação final

- [x] 5.1 Documentar `API_TIMEOUT_S`, o campo de conversa, “Nova conversa” e o feedback de upload no `README.md`; verificar que os comandos e exemplos permanecem executáveis.
- [x] 5.2 Rodar `./venv/bin/python -m pytest -q`, incluindo `AppTest.from_file`; verificar suíte verde.
- [x] 5.3 Validar ponta a ponta com a API em execução e Ollama simulado, enviando uma pergunta cuja resposta contenha `"O tema do livro"`; verificar que o texto aparece com espaços corretos e sem erro 500.
