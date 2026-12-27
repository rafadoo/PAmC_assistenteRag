# Spec Delta

## ADDED Requirements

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
