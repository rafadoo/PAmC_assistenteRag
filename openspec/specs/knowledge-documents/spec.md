# knowledge-documents Specification

## Purpose

Define o ciclo de vida de documentos textuais e arquivos na base de conhecimento, garantindo identificadores consistentes, tags normalizadas, escopo por contexto e limpeza confiável de dados e arquivos físicos.

## Requirements

### Requirement: Identificador consistente de documento

O `doc_id` devolvido no upload SHALL ser o identificador aceito por busca, atualização, download e remoção, em todos os formatos de upload.

#### Scenario: Upload e uso do identificador

- **WHEN** um documento é criado por qualquer endpoint de upload
- **THEN** o `doc_id` retornado pode ser usado diretamente em todas as operações posteriores sobre o documento

### Requirement: Normalização de tags

O sistema SHALL armazenar `tags` como lista de strings não vazias, aparadas e sem duplicatas, usando o mesmo formato em upload, listagem, busca, atualização e contagem.

#### Scenario: Tags com espaços e duplicatas

- **WHEN** um documento é enviado com tags `" cliente "`, `"cliente"` e `""`
- **THEN** a lista persistida contém apenas `"cliente"` uma vez

#### Scenario: Atualização de tags

- **WHEN** as tags de um documento são atualizadas
- **THEN** a nova lista substitui a anterior e passa a ser usada em filtros e contagens

### Requirement: Upload de conteúdo textual

O sistema SHALL aceitar título, conteúdo e tags, associá-los ao contexto resolvido e permitir upload de vários documentos em uma única requisição, retornando a quantidade efetivamente inserida.

#### Scenario: Upload único

- **WHEN** um documento textual é enviado com tags válidas
- **THEN** o documento é indexado no contexto informado e seu `doc_id` é retornado

#### Scenario: Upload múltiplo

- **WHEN** uma requisição contém vários documentos
- **THEN** todos são processados na mesma operação e o total retornado corresponde aos documentos criados

### Requirement: Upload de arquivo seguro

O sistema SHALL salvar arquivos com nome gerado, usar apenas o nome base do arquivo original como metadado, validar extensão e tamanho e rejeitar nomes com componentes de diretório.

#### Scenario: Nome de arquivo com caminho

- **WHEN** um upload informa filename `../../etc/passwd`
- **THEN** o sistema rejeita a requisição com 400 e não grava arquivo fora do diretório permitido

#### Scenario: Arquivo acima do limite

- **WHEN** um arquivo excede o tamanho máximo configurado
- **THEN** o sistema responde com 413 e não cria registro nem arquivo persistente

### Requirement: Listagem paginada e filtrada

O sistema SHALL listar documentos do contexto com paginação (`page`, `page_size`), filtro opcional por tags e metadados de título, origem de arquivo e data de criação, informando o total de registros.

#### Scenario: Listagem com filtro

- **WHEN** um cliente solicita a segunda página de documentos de um contexto filtrados por tag
- **THEN** apenas documentos daquele contexto com a tag são retornados, acompanhados do total

#### Scenario: Isolamento na listagem

- **WHEN** documentos existem em dois contextos
- **THEN** a listagem de um contexto não inclui documentos do outro

### Requirement: Busca de documentos

O sistema SHALL permitir buscar documentos por similaridade, com `k` configurável, filtros por contexto e tags e retorno do score de similaridade, sem cruzar contextos.

#### Scenario: Busca filtrada

- **WHEN** um cliente busca por um termo informando contexto e tag
- **THEN** são retornados apenas documentos daquele contexto com a tag, ordenados por score

### Requirement: Atualização e remoção atômicas

O sistema SHALL atualizar metadados e remover documentos junto de todos os seus chunks e arquivo físico associado; a remoção SHALL ser idempotente para documentos inexistentes.

#### Scenario: Atualização de documento de outro contexto

- **WHEN** um cliente tenta atualizar um `doc_id` pertencente a outro contexto
- **THEN** o sistema responde com 404 e nada é alterado

#### Scenario: Remoção de arquivo

- **WHEN** um documento com arquivo associado é removido
- **THEN** seus chunks, o registro e o arquivo físico deixam de existir

#### Scenario: Remoção repetida

- **WHEN** o mesmo `doc_id` é removido duas vezes
- **THEN** a segunda chamada responde com sucesso sem erro

### Requirement: Download seguro

O sistema SHALL devolver o arquivo original pelo `doc_id`, usando o caminho persistido no registro e o nome original apenas como nome de download, respondendo 404 se o arquivo físico estiver ausente.

#### Scenario: Download de arquivo existente

- **WHEN** um cliente autenticado solicita o download de um documento com arquivo
- **THEN** o arquivo é entregue com o nome original e conteúdo íntegro

#### Scenario: Arquivo ausente

- **WHEN** o registro existe, mas o arquivo físico foi removido externamente
- **THEN** o sistema responde com 404 e não expõe o caminho interno

### Requirement: Contagem por contexto e tag

O sistema SHALL informar o total de documentos e a contagem por tag, tratando cada tag como item independente e aplicando o mesmo filtro de contexto usado na listagem.

#### Scenario: Contagem correta de tags

- **WHEN** dois documentos possuem as tags `cliente` e `cadastro`
- **THEN** `count_by_tag` reporta `cliente: 2` e `cadastro: 2`, sem contar caracteres

### Requirement: Compatibilidade de rotas de arquivo

O endpoint `DELETE /docs/file/{doc_id}` SHALL continuar disponível como alias de `DELETE /docs/{doc_id}`, com o mesmo comportamento de limpeza.

#### Scenario: Alias legado

- **WHEN** um cliente usa a rota legada de remoção de arquivo
- **THEN** documento, chunks e arquivo são removidos como na rota canônica
