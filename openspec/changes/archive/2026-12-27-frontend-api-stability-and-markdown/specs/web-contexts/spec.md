# Spec Delta

## MODIFIED Requirements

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
