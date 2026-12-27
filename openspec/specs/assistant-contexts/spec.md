# assistant-contexts Specification

## Purpose

Define como assistentes especializados por domínio são descritos, criados e selecionados, permitindo que personas, modelos e bases de conhecimento distintas coexistam na mesma API sem vazamento entre elas.

## Requirements

### Requirement: Contexto padrão e fallback

Quando uma requisição não informa `context_id`, o sistema SHALL usar o contexto padrão `erp`. Quando `context_id` é informado explicitamente e não existe ou está inativo, o sistema SHALL responder com 404 sem aplicar fallback.

#### Scenario: Requisição sem contexto

- **WHEN** uma requisição de chat ou documento é enviada sem `context_id`
- **THEN** o sistema associa a operação ao contexto `erp` e continua o processamento

#### Scenario: Contexto inexistente informado

- **WHEN** uma requisição informa `context_id` com slug não cadastrado
- **THEN** o sistema responde com 404 e não cria registros nem consulta a base vetorial

### Requirement: Cadastro de contextos

O sistema SHALL permitir criar contextos autenticados com slug único, nome, `system_prompt`, modelo padrão e indicação de ativo, persistindo todas as configurações.

#### Scenario: Criação bem-sucedida

- **WHEN** um contexto com slug único é criado com modelo e prompt informados
- **THEN** o sistema persiste o contexto e o disponibiliza imediatamente para chat e documentos

#### Scenario: Slug duplicado

- **WHEN** um segundo contexto é criado com slug já existente
- **THEN** o sistema responde com 409 e mantém o contexto original inalterado

### Requirement: Consulta de contextos

O sistema SHALL permitir listar contextos ativos e consultar um contexto pelo slug, expondo nome, slug, modelo padrão e prompt, sem expor segredos de configuração.

#### Scenario: Listagem

- **WHEN** um cliente autenticado solicita a lista de contextos
- **THEN** o sistema retorna os contextos cadastrados com seus slugs e modelos padrão

### Requirement: Atualização de contextos

O sistema SHALL permitir alterar nome, prompt do sistema, modelo padrão e configuração de recuperação de um contexto existente, sem afetar os demais contextos.

#### Scenario: Troca de persona

- **WHEN** o `system_prompt` de um contexto é atualizado
- **THEN** as próximas requisições daquele contexto usam o novo prompt e os outros contextos permanecem com o prompt anterior

### Requirement: Remoção lógica de contextos

O sistema SHALL permitir remover apenas contextos não padrão, marcando-os como inativos e preservando seus registros históricos; o contexto `erp` SHALL NOT ser removido.

#### Scenario: Remoção de contexto não padrão

- **WHEN** um contexto não padrão é removido
- **THEN** ele deixa de ser aceito em novas requisições e seus documentos e histórico são preservados

#### Scenario: Tentativa de remoção do padrão

- **WHEN** um cliente tenta remover o contexto `erp`
- **THEN** o sistema responde com 409 e o contexto permanece ativo

### Requirement: Seed de contextos iniciais

O sistema SHALL criar, de forma idempotente, os contextos iniciais `erp`, `specs-sdd`, `estudos`, `suporte` e `audio-reunioes`, cada um com persona própria e modelo inicial herdado de `OLLAMA_MODEL`, sem fixar um nome de modelo hardcoded.

#### Scenario: Inicialização em banco vazio

- **WHEN** a aplicação é inicializada pela primeira vez com `OLLAMA_MODEL` configurado
- **THEN** os cinco contextos iniciais existem com o modelo igual a `OLLAMA_MODEL` e o contexto `erp` está marcado como padrão

#### Scenario: Inicialização repetida

- **WHEN** a inicialização é executada novamente
- **THEN** nenhum contexto é duplicado e configurações já personalizadas são preservadas
