# Spec Delta

## MODIFIED Requirements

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
