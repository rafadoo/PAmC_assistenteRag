# Spec Delta

## Purpose

Define a experiência inicial da interface: configuração do endereço da API, autenticação por token com persistência no navegador e apresentação consistente de erros.

## ADDED Requirements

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
