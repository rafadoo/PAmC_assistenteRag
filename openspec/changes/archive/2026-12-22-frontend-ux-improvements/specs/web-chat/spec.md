# Spec Delta

## ADDED Requirements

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
