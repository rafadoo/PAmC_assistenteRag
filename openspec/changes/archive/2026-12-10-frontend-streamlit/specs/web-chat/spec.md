# Spec Delta

## Purpose

Permite conversar com cada assistente por contexto, acompanhar a resposta progressivamente e consultar o histórico persistido da sessão.

## ADDED Requirements

### Requirement: Seleção do assistente

A aplicação SHALL listar os contextos disponíveis e permitir escolher qual assistente receberá a pergunta, usando `erp` como seleção inicial.

#### Scenario: Abertura do chat

- **WHEN** o usuário abre a área de chat
- **THEN** os contextos disponíveis são exibidos e `erp` vem selecionado por padrão

### Requirement: Pergunta com resposta progressiva

A aplicação SHALL enviar a pergunta ao contexto selecionado e exibir os tokens da resposta à medida que chegam, até que a resposta esteja completa.

#### Scenario: Pergunta respondida

- **WHEN** o usuário envia uma pergunta
- **THEN** a resposta aparece progressivamente e permanece completa ao final do fluxo

#### Scenario: Falha durante a resposta

- **WHEN** a API falha durante o streaming
- **THEN** o erro é exibido e a aplicação continua utilizável

### Requirement: Identificação da conversa

A aplicação SHALL manter identificadores de sessão e de usuário editáveis e associá-los a cada pergunta enviada.

#### Scenario: Troca de sessão

- **WHEN** o usuário informa um novo identificador de sessão
- **THEN** as próximas perguntas e o histórico passam a usar essa sessão

### Requirement: Histórico escopado

A aplicação SHALL consultar o histórico da sessão no contexto selecionado, exibindo apenas as mensagens daquele contexto.

#### Scenario: Troca de contexto

- **WHEN** o usuário troca o contexto selecionado
- **THEN** apenas as mensagens da sessão naquele contexto são exibidas
