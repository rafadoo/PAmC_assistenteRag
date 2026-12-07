# rag-vector-store Specification

## Purpose

Define como o conhecimento é representado vetorialmente no PostgreSQL com `pgvector`, como textos longos são divididos em chunks e como a recuperação e a migração do Chroma preservam isolamento e rastreabilidade.

## Requirements

### Requirement: Armazenamento vetorial dimensionado

O sistema SHALL armazenar embeddings no PostgreSQL com dimensão compatível com o modelo `nomic-embed-text` e SHALL rejeitar vetores de dimensão divergente, mantendo metadados estruturados por chunk.

#### Scenario: Ingestão consistente

- **WHEN** um texto é indexado com o modelo de embedding configurado
- **THEN** cada chunk é persistido com vetor de dimensão correta e metadados de documento e contexto

#### Scenario: Dimensão incompatível

- **WHEN** um vetor de dimensão diferente da configurada é enviado ao banco
- **THEN** a operação é rejeitada com erro explícito e nenhum chunk inválido é gravado

### Requirement: Chunking com sobreposição

O sistema SHALL dividir textos longos em chunks de tamanho configurável com sobreposição configurável, registrando índice do chunk, documento de origem, título, contexto, tags e página quando aplicável.

#### Scenario: Documento longo

- **WHEN** um documento maior que o tamanho configurado é ingerido
- **THEN** múltiplos chunks são criados com sobreposição entre adjacentes e metadados que permitem reconstruir a origem

#### Scenario: PDF com páginas

- **WHEN** um PDF é ingerido
- **THEN** cada chunk mantém o número da página de origem quando essa informação estiver disponível no arquivo

### Requirement: Busca filtrada por contexto

A recuperação SHALL aplicar filtro obrigatório de contexto e filtros opcionais de tags antes da ordenação por similaridade, retornando `k` resultados com score.

#### Scenario: Isolamento obrigatório

- **WHEN** termos idênticos existem em documentos de dois contextos
- **THEN** a busca em um contexto retorna somente chunks daquele contexto

#### Scenario: Resultado ordenado

- **WHEN** vários chunks correspondem à consulta
- **THEN** são retornados no máximo `k` chunks, ordenados do maior para o menor score

### Requirement: Consistência após mutação

A atualização de metadados de um documento SHALL refletir nos metadados de seus chunks, e a remoção SHALL excluir todos os chunks daquele documento na mesma operação lógica.

#### Scenario: Atualização propagada

- **WHEN** o título ou as tags de um documento mudam
- **THEN** buscas filtradas passam a usar os novos metadados em todos os chunks

#### Scenario: Chunks órfãos

- **WHEN** um documento é removido
- **THEN** nenhum chunk associado permanece recuperável

### Requirement: Migração única do Chroma

O sistema SHALL importar os registros existentes de `db_docs` exatamente uma vez, descartando documentos com conteúdo vazio, IDs inválidos ou arquivo referenciado inexistente, e SHALL registrar um relatório do que foi importado e ignorado.

#### Scenario: Importação bem-sucedida

- **WHEN** a migração é executada sobre o estado atual de `db_docs`
- **THEN** documentos válidos são recriados como documentos e chunks no contexto `erp`, com tags normalizadas

#### Scenario: Registro inválido

- **WHEN** a migração encontra um documento com conteúdo vazio ou `file_path` inexistente
- **THEN** ele é ignorado, registrado no relatório e não interrompe a migração dos demais

#### Scenario: Execução repetida

- **WHEN** o script de migração é executado novamente
- **THEN** nenhum documento ou chunk é duplicado

### Requirement: Desativação do Chroma

Após a migração, o sistema SHALL operar sem dependência de `chromadb` ou `langchain-chroma` em tempo de execução, embora os arquivos antigos possam permanecer para auditoria.

#### Scenario: Inicialização sem Chroma

- **WHEN** a aplicação é iniciada com `db_docs` ausente
- **THEN** a API inicia normalmente e consulta apenas o PostgreSQL
