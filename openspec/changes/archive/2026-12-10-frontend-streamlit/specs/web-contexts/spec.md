# Spec Delta

## Purpose

Permite administrar os assistentes/contextos pela interface, criando, listando, atualizando e removendo logicamente cada assistente.

## ADDED Requirements

### Requirement: Listagem de contextos

A aplicação SHALL exibir os contextos ativos com slug, nome, modelo padrão e situação.

#### Scenario: Abertura da área

- **WHEN** o usuário abre a área de contextos
- **THEN** os contextos ativos são listados com slug, nome, modelo e situação

### Requirement: Criação e atualização

A aplicação SHALL oferecer formulário para criar e atualizar a persona, o modelo e os parâmetros de recuperação de um contexto.

#### Scenario: Criação bem-sucedida

- **WHEN** um contexto com slug novo é criado
- **THEN** ele passa a constar na listagem e a ser selecionável no chat

#### Scenario: Slug duplicado

- **WHEN** o usuário cria um contexto com slug já existente
- **THEN** o erro de conflito é exibido e o contexto original permanece inalterado

### Requirement: Remoção lógica

A aplicação SHALL permitir remover contextos não padrão somente após confirmação e SHALL impedir a remoção do contexto padrão.

#### Scenario: Remoção confirmada

- **WHEN** o usuário confirma a remoção de um contexto não padrão
- **THEN** ele deixa de ser listado como ativo e seus registros são preservados

#### Scenario: Contexto padrão

- **WHEN** o usuário tenta remover o contexto padrão
- **THEN** o erro de conflito é exibido e o contexto permanece ativo
