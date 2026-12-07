# api-platform Specification

## Purpose

Define o contrato transversal da API: autenticação por token, respostas de erro previsíveis, limites de tempo em integrações externas e health check que não exponha detalhes internos de infraestrutura.

## Requirements

### Requirement: Autenticação obrigatória

Todas as rotas de chat, documentos e contextos SHALL exigir token Bearer válido; o sistema SHALL falhar na inicialização caso nenhum token esteja configurado, e SHALL responder 401 para token ausente ou inválido.

#### Scenario: Token válido

- **WHEN** um cliente envia um token Bearer correto
- **THEN** a requisição é processada normalmente

#### Scenario: Token inválido

- **WHEN** um cliente envia token ausente, malformado ou incorreto
- **THEN** o sistema responde com 401 e corpo JSON estruturado

### Requirement: Contrato de erros

O sistema SHALL responder erros em JSON com campo `detail`, usando códigos previsíveis: 400 para entrada inválida, 401 para autenticação, 404 para recurso inexistente, 409 para conflito, 413 para arquivo grande, 422 para processamento inválido e 502/504 para falha de integração externa.

#### Scenario: Recurso inexistente

- **WHEN** um cliente solicita um documento inexistente
- **THEN** o sistema responde com 404 e `detail` descreve apenas o recurso não encontrado

#### Scenario: Falha de integração

- **WHEN** uma chamada externa falha
- **THEN** o sistema responde com 502 ou 504 sem incluir endereços, credenciais ou stack trace

### Requirement: Health check seguro

O endpoint `/health` SHALL ser público e informar status da aplicação, modelo e contexto padrão e conectividade com o banco, sem divulgar host do Ollama, tokens ou caminhos internos.

#### Scenario: Health nominal

- **WHEN** um cliente consulta `/health`
- **THEN** a resposta informa `status`, modelo padrão, contexto padrão e disponibilidade do banco

#### Scenario: Banco indisponível

- **WHEN** o PostgreSQL não está acessível
- **THEN** `/health` reporta situação degradada sem expor a string de conexão

### Requirement: Chamadas externas limitadas

O sistema SHALL definir timeout para chamadas ao Ollama e ao serviço de embeddings e SHALL registrar falhas de forma controlada, sem expor segredos em logs ou respostas.

#### Scenario: Timeout de embedding

- **WHEN** o serviço de embeddings excede o timeout durante uma ingestão
- **THEN** a ingestão é abortada com erro estruturado e nenhum registro parcial é mantido
