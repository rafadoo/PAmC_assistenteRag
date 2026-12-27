# Spec Delta

## ADDED Requirements

### Requirement: Feedback visual no upload

A aplicação SHALL indicar que um upload está em andamento e confirmar o resultado com o identificador do documento ao concluir.

#### Scenario: Upload em andamento

- **WHEN** o usuário envia um texto ou arquivo
- **THEN** um indicador de processamento é exibido até a resposta da API

#### Scenario: Upload concluído

- **WHEN** a API confirma a criação do documento
- **THEN** o identificador retornado é exibido de forma destacada

### Requirement: Apresentação aprimorada de documentos

A aplicação SHALL apresentar documentos em formato tabular com paginação, tags legíveis e contagem por tag, e exibir resultados de busca com score formatado e trecho.

#### Scenario: Listagem de documentos

- **WHEN** a aba de listagem é aberta
- **THEN** documentos, tags, origem e paginação são exibidos em tabela

#### Scenario: Resultado de busca

- **WHEN** a busca retorna documentos
- **THEN** cada resultado mostra título, score formatado e trecho legível

### Requirement: Confirmação de remoção mais clara

A aplicação SHALL solicitar uma confirmação explícita antes de remover um documento e preservá-lo quando a ação for cancelada.

#### Scenario: Confirmação aceita

- **WHEN** o usuário confirma a remoção
- **THEN** o documento desaparece da listagem e da contagem

#### Scenario: Confirmação cancelada

- **WHEN** o usuário cancela a remoção
- **THEN** o documento permanece inalterado
