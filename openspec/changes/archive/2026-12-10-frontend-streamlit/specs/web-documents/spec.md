# Spec Delta

## Purpose

Permite gerenciar a base de conhecimento do contexto selecionado pela interface, cobrindo upload, listagem, busca, atualização, remoção e download.

## ADDED Requirements

### Requirement: Upload de texto e arquivos

A aplicação SHALL oferecer formulário para enviar documento textual e arquivo, ambos com título, tags e contexto de destino, exibindo o identificador retornado.

#### Scenario: Upload bem-sucedido

- **WHEN** um documento ou arquivo é enviado com dados válidos
- **THEN** o identificador retornado é exibido e a listagem é atualizada

#### Scenario: Formato não aceito

- **WHEN** o arquivo enviado tem formato não suportado pela API
- **THEN** a mensagem de erro da API é exibida e nenhum documento é criado

### Requirement: Listagem paginada e contagem

A aplicação SHALL listar documentos do contexto com paginação e filtro por tags e exibir a contagem total e por tag daquele contexto.

#### Scenario: Mudança de filtro

- **WHEN** o usuário altera a página ou as tags filtradas
- **THEN** a lista e a contagem são recarregadas com os novos critérios

### Requirement: Busca por similaridade

A aplicação SHALL enviar consultas de busca com contexto, quantidade de resultados e tags opcionais, exibindo título, score e trecho de cada resultado.

#### Scenario: Resultados encontrados

- **WHEN** a busca encontra documentos
- **THEN** são exibidos título, score e trecho de cada resultado

#### Scenario: Sem resultados

- **WHEN** a busca não retorna documentos
- **THEN** a aplicação informa que não há resultados para os critérios informados

### Requirement: Atualização e remoção

A aplicação SHALL permitir editar título e tags de um documento e remover documentos somente após confirmação do usuário.

#### Scenario: Remoção confirmada

- **WHEN** o usuário confirma a remoção de um documento
- **THEN** o documento desaparece da listagem e da contagem

#### Scenario: Remoção cancelada

- **WHEN** o usuário cancela a confirmação
- **THEN** o documento permanece inalterado

### Requirement: Download de arquivo

A aplicação SHALL disponibilizar o download do arquivo original para documentos que possuem arquivo associado.

#### Scenario: Download solicitado

- **WHEN** o usuário solicita o download de um documento com arquivo
- **THEN** o arquivo original é entregue com seu nome de origem
