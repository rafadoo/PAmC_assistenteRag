# web-app-shell Specification

## Purpose

Define a experiência inicial da interface: configuração do endereço da API, autenticação por token com persistência no navegador e apresentação consistente de erros.

## Requirements

### Requirement: Endereço configurável da API

A aplicação SHALL usar o endereço definido em `API_BASE_URL` para todas as chamadas, com fallback para `http://127.0.0.1:8000` quando a variável não estiver definida.

#### Scenario: Sem configuração explícita

- **WHEN** `API_BASE_URL` não é definida
- **THEN** a aplicação usa o endereço local padrão para todas as chamadas

### Requirement: Token informado pelo usuário

A aplicação SHALL solicitar o token uma vez, reutilizá-lo em todas as requisições como credencial Bearer e restaurá-lo automaticamente após recarregar a página.

#### Scenario: Token informado

- **WHEN** o usuário informa um token na interface
- **THEN** todas as chamadas passam a enviar esse token como credencial Bearer

#### Scenario: Recarga da página

- **WHEN** a página é recarregada na mesma sessão do navegador
- **THEN** o token é restaurado sem que o usuário precise informá-lo novamente

### Requirement: Sessão inválida

A aplicação SHALL descartar o token e voltar a solicitar a credencial quando a API responder com 401.

#### Scenario: Token rejeitado

- **WHEN** uma chamada qualquer retorna 401
- **THEN** o token é descartado e o campo de credencial é reapresentado ao usuário

### Requirement: Erros legíveis

A aplicação SHALL apresentar mensagens compreensíveis para respostas 4xx e 5xx, sem exibir detalhes internos ou rastros de execução.

#### Scenario: Falha da API

- **WHEN** a API retorna um erro 4xx ou 5xx
- **THEN** o usuário vê apenas a mensagem de erro apropriada, sem rastro de execução

### Requirement: Inicialização pelo comando documentado

A aplicação SHALL iniciar e renderizar a interface quando executada por `streamlit run frontend/app.py` a partir da raiz do repositório, sem exigir `PYTHONPATH` nem qualquer variável adicional.

#### Scenario: Execução padrão

- **WHEN** a interface é iniciada com o comando documentado a partir da raiz do repositório
- **THEN** os módulos do frontend são carregados e a tela é exibida sem erro de importação

#### Scenario: Execução do arquivo em testes

- **WHEN** o arquivo `frontend/app.py` é executado diretamente por um teste
- **THEN** a importação do pacote `frontend` é resolvida sem `ModuleNotFoundError`

### Requirement: Timeout configurável

A aplicação SHALL usar o valor de `API_TIMEOUT_S` para o timeout das chamadas à API, com padrão de 300 segundos quando a variável não estiver definida.

#### Scenario: Sem configuração explícita

- **WHEN** `API_TIMEOUT_S` não é definida
- **THEN** as chamadas usam timeout de 300 segundos

#### Scenario: Configuração personalizada

- **WHEN** `API_TIMEOUT_S` é definida com valor válido
- **THEN** esse valor é aplicado ao cliente HTTP da aplicação

### Requirement: Status da API na interface

A aplicação SHALL exibir na barra lateral o status da API e o modelo/contexto padrão obtidos do endpoint público de health, sem expor segredos.

#### Scenario: API disponível

- **WHEN** a API responde ao health check
- **THEN** a barra lateral informa que o serviço está disponível

#### Scenario: API indisponível

- **WHEN** o health check falha
- **THEN** a barra lateral informa que o serviço está indisponível, sem detalhes internos

### Requirement: Feedback visual consistente

A aplicação SHALL usar avisos temporários e indicadores de processamento para ações demoradas, mantendo as mensagens em português e sem rastros de execução.

#### Scenario: Ação demorada

- **WHEN** uma operação demorada é iniciada
- **THEN** um indicador de processamento é exibido até sua conclusão

#### Scenario: Aviso de conclusão

- **WHEN** uma operação termina com sucesso
- **THEN** um aviso temporário é exibido ao usuário
