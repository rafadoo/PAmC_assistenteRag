# web-contexts Specification

## Purpose

Permite administrar os assistentes/contextos pela interface, criando, listando, atualizando e removendo logicamente cada assistente.

## Requirements

### Requirement: Listagem de contextos

A aplicação SHALL exibir os contextos ativos com slug, nome, modelo padrão e situação.

#### Scenario: Abertura da área

- **WHEN** o usuário abre a área de contextos
- **THEN** os contextos ativos são listados com slug, nome, modelo e situação

### Requirement: Criação e atualização

A aplicação SHALL oferecer formulário para criar e atualizar a persona, o modelo e os parâmetros de recuperação de um contexto, normalizando texto e enviando `null` (ou omitindo o campo) quando o modelo informado na edição estiver vazio, de modo a não persistir string vazia.

#### Scenario: Criação bem-sucedida

- **WHEN** um contexto com slug novo é criado
- **THEN** ele passa a constar na listagem e a ser selecionável no chat

#### Scenario: Slug duplicado

- **WHEN** o usuário cria um contexto com slug já existente
- **THEN** o erro de conflito é exibido e o contexto original permanece inalterado

#### Scenario: Modelo deixado em branco na edição

- **WHEN** o usuário limpa o campo "Modelo" ao editar um contexto e salva
- **THEN** a requisição não envia string vazia como modelo e o contexto permanece sem modelo persistido inválido

### Requirement: Remoção lógica

A aplicação SHALL permitir remover contextos não padrão somente após confirmação e SHALL impedir a remoção do contexto padrão.

#### Scenario: Remoção confirmada

- **WHEN** o usuário confirma a remoção de um contexto não padrão
- **THEN** ele deixa de ser listado como ativo e seus registros são preservados

#### Scenario: Contexto padrão

- **WHEN** o usuário tenta remover o contexto padrão
- **THEN** o erro de conflito é exibido e o contexto permanece ativo

### Requirement: Apresentação em cartões

A aplicação SHALL exibir cada contexto em um cartão com slug, nome, modelo, situação e trecho da persona.

#### Scenario: Abertura da área

- **WHEN** o usuário abre a área de contextos
- **THEN** os contextos ativos aparecem em cartões com as informações principais

### Requirement: Validação dos formulários

A aplicação SHALL validar campos obrigatórios e a relação entre tamanho e sobreposição de chunk antes de enviar o formulário, exibindo mensagens legíveis.

#### Scenario: Campo obrigatório ausente

- **WHEN** o usuário envia um formulário sem slug ou nome
- **THEN** a aplicação informa quais campos são obrigatórios e não chama a API

#### Scenario: Sobreposição inválida

- **WHEN** a sobreposição informada é maior ou igual ao tamanho do chunk
- **THEN** a aplicação exibe aviso e não envia a requisição
