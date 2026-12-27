# Spec Delta

## ADDED Requirements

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
