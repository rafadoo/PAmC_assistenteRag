# web-chat Specification

## Purpose

Permite conversar com cada assistente por contexto, acompanhar a resposta progressivamente e consultar o histórico persistido da sessão.

## Requirements

### Requirement: Seleção do assistente

A aplicação SHALL listar os contextos disponíveis e permitir escolher qual assistente receberá a pergunta, usando `erp` como seleção inicial.

#### Scenario: Abertura do chat

- **WHEN** o usuário abre a área de chat
- **THEN** os contextos disponíveis são exibidos e `erp` vem selecionado por padrão

### Requirement: Pergunta com resposta progressiva

A aplicação SHALL enviar a pergunta ao contexto selecionado e exibir os tokens da resposta progressivamente com `st.markdown`, sem inserir caracteres de cursor dentro do conteúdo Markdown, usando um indicador de progresso separado e sincronizando a exibição final com o histórico persistido ao concluir.

#### Scenario: Pergunta respondida

- **WHEN** o usuário envia uma pergunta
- **THEN** a resposta aparece progressivamente, o indicador de progresso fica fora do texto e a resposta completa em Markdown permanece idêntica à exibida no histórico ao final

#### Scenario: Falha durante a resposta

- **WHEN** a API falha durante o streaming
- **THEN** o erro é exibido e a aplicação continua utilizável

### Requirement: Identificação da conversa

A aplicação SHALL manter identificadores de sessão e de usuário editáveis e associá-los à pergunta enviada, normalizando espaços e usando os valores padrão quando os campos ficarem vazios ou contiverem apenas espaços.

#### Scenario: Troca de sessão

- **WHEN** o usuário informa um novo identificador de sessão
- **THEN** as próximas perguntas e o histórico passam a usar essa sessão

#### Scenario: Identificador em branco

- **WHEN** o usuário deixa o campo de sessão ou de usuário vazio ou apenas com espaços
- **THEN** a aplicação envia o identificador padrão correspondente, sem criar sessões com espaços em branco

### Requirement: Histórico escopado

A aplicação SHALL consultar o histórico da sessão no contexto selecionado, exibindo apenas as mensagens daquele contexto.

#### Scenario: Troca de contexto

- **WHEN** o usuário troca o contexto selecionado
- **THEN** apenas as mensagens da sessão naquele contexto são exibidas

### Requirement: Streaming com espaços preservados

A aplicação SHALL preservar os espaços enviados pelo modelo nos tokens SSE e exibir a resposta final com as palavras corretamente separadas.

#### Scenario: Tokens com espaços

- **WHEN** o streaming envia tokens como `"O"`, `" tema"`, `" do"` e `" livro"`
- **THEN** a resposta exibida é `"O tema do livro"`, sem palavras coladas

#### Scenario: Linhas vazias no stream

- **WHEN** o stream contém linhas vazias ou apenas retorno de carro
- **THEN** essas linhas são ignoradas sem alterar o texto exibido

### Requirement: Interface de conversa

A aplicação SHALL oferecer um campo de envio no estilo conversa, manter as mensagens visíveis na interface e permitir iniciar uma nova conversa sem apagar o histórico da API.

#### Scenario: Envio de pergunta

- **WHEN** o usuário envia uma pergunta pelo campo de conversa
- **THEN** a mensagem aparece como usuário e a resposta como assistente, na ordem da conversa

#### Scenario: Nova conversa

- **WHEN** o usuário aciona a ação “Nova conversa”
- **THEN** a conversa visível é limpa e um novo identificador de sessão passa a ser usado

### Requirement: Recuperação de erros no chat

A aplicação SHALL informar falhas de streaming com mensagem legível e manter o campo de pergunta disponível para nova tentativa.

#### Scenario: Falha durante o streaming

- **WHEN** a chamada de streaming falha
- **THEN** o erro é exibido sem rastro de execução e o campo de pergunta continua utilizável

### Requirement: Exibição integral do histórico da sessão

A aplicação SHALL exibir todas as mensagens devolvidas pela API para a sessão e o contexto selecionados, sem descartar mensagens antigas por um limite fixo de quantidade, e SHALL sinalizar falhas de conclusão do streaming sem apresentar texto parcial como resposta finalizada.

#### Scenario: Conversa com mais de vinte mensagens

- **WHEN** o histórico da sessão contém mais de 20 mensagens no contexto selecionado
- **THEN** todas as mensagens retornadas pela API são exibidas na ordem cronológica, sem corte das mais antigas

#### Scenario: Streaming interrompido por resposta incompleta

- **WHEN** a API reporta que a geração foi encerrada por limite ou falha durante o streaming
- **THEN** a aplicação exibe mensagem de erro legível, mantém o campo de pergunta disponível e não apresenta o fragmento recebido como resposta concluída
