# file-ingestion Specification

## Purpose

Define a extração de conteúdo de arquivos e áudio, garantindo que formatos suportados sejam processados corretamente sem bloquear outras requisições e sem deixar arquivos temporários ou registros órfãos.

## Requirements

### Requirement: Formatos suportados

O sistema SHALL aceitar `.txt`, `.docx`, `.doc` e `.pdf`, além de `.mp3`, `.wav` e `.m4a` via transcrição, rejeitando qualquer outro formato com 400.

#### Scenario: Formato inválido

- **WHEN** um arquivo com extensão não suportada é enviado
- **THEN** o sistema responde com 400 e não cria registro, chunks ou arquivo persistente

#### Scenario: Áudio transcrito

- **WHEN** um arquivo `.mp3` é enviado a um contexto
- **THEN** o texto transcrito é extraído, dividido em chunks e associado ao documento naquele contexto

### Requirement: Extração sem bloqueio

As operações de leitura, extração e transcrição SHALL ser executadas fora do event loop da aplicação, permitindo que outras requisições sejam atendidas durante o processamento.

#### Scenario: Upload concorrente

- **WHEN** um arquivo grande está sendo processado e uma requisição de health chega
- **THEN** o health responde sem aguardar a conclusão da extração

### Requirement: Arquivos temporários seguros

O sistema SHALL usar diretório e nomes únicos para arquivos temporários e SHALL removê-los ao final, inclusive quando a extração falhar.

#### Scenario: Falha na extração

- **WHEN** um arquivo corrompido causa erro na extração
- **THEN** nenhum arquivo temporário permanece e o cliente recebe erro estruturado

### Requirement: Limites e erros de processamento

O sistema SHALL rejeitar arquivos acima do limite configurado com 413 e SHALL responder com 422 quando o conteúdo extraído estiver vazio ou a transcrição falhar.

#### Scenario: PDF sem texto

- **WHEN** um PDF não contém texto extraível
- **THEN** o sistema responde com 422 e não indexa chunks vazios

#### Scenario: Conteúdo válido

- **WHEN** um `.docx` contém parágrafos válidos
- **THEN** o texto é preservado com quebras de linha entre parágrafos e enviado ao chunking

### Requirement: Rastreabilidade da origem

O texto extraido de arquivos SHALL manter a associação com o nome original e com o caminho persistido, de modo que download e remoção operem sobre o mesmo arquivo.

#### Scenario: Metadados do arquivo

- **WHEN** um arquivo é ingerido com sucesso
- **THEN** o documento resultante registra nome original, caminho gerado, contexto e tipo de origem
