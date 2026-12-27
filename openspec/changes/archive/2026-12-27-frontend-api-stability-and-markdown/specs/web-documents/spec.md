# Spec Delta

## MODIFIED Requirements

### Requirement: Upload de texto e arquivos

A aplicação SHALL oferecer formulário para enviar documento textual e arquivo, ambos com título, tags e contexto de destino, exibindo o identificador retornado e avisando o usuário quando o envio de arquivo for acionado sem nenhum arquivo selecionado.

#### Scenario: Upload bem-sucedido

- **WHEN** um documento ou arquivo é enviado com dados válidos
- **THEN** o identificador retornado é exibido e a listagem é atualizada

#### Scenario: Formato não aceito

- **WHEN** o arquivo enviado tem formato não suportado pela API
- **THEN** a mensagem de erro da API é exibida e nenhum documento é criado

#### Scenario: Envio de arquivo sem seleção

- **WHEN** o usuário aciona "Enviar arquivo" sem selecionar um arquivo
- **THEN** a aplicação exibe aviso ao usuário e não envia requisição à API

### Requirement: Listagem paginada e contagem

A aplicação SHALL listar documentos do contexto com paginação e filtro por tags e exibir a contagem total e por tag daquele contexto, consultando a API somente quando a aba de listagem for aberta ou quando os critérios/contexto forem alterados ou atualizados explicitamente.

#### Scenario: Mudança de filtro

- **WHEN** o usuário altera a página ou as tags filtradas
- **THEN** a lista e a contagem são recarregadas com os novos critérios

#### Scenario: Navegação sem mudança de critérios

- **WHEN** o usuário interage em outras abas ou campos sem alterar página, tags ou contexto
- **THEN** novas chamadas de listagem e contagem não são disparadas

### Requirement: Busca por similaridade

A aplicação SHALL enviar consultas de busca com contexto, quantidade de resultados e tags opcionais, exibindo título, score e trecho de cada resultado, e SHALL controlar explicitamente se uma busca foi executada para exibir o estado vazio somente após uma tentativa sem resultados.

#### Scenario: Resultados encontrados

- **WHEN** a busca encontra documentos
- **THEN** são exibidos título, score e trecho de cada resultado

#### Scenario: Sem resultados

- **WHEN** a busca não retorna documentos
- **THEN** a aplicação informa que não há resultados para os critérios informados

#### Scenario: Troca de contexto ou critérios após busca

- **WHEN** o usuário altera o contexto, a consulta ou as tags após uma busca
- **THEN** os resultados anteriores deixam de ser exibidos como resultado válido até uma nova busca
