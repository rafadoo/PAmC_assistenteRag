# llm-generation-budget Specification

## Purpose

Define o orçamento de contexto e geração aplicado às chamadas ao provedor de linguagem e a detecção de respostas incompletas, para que perguntas com RAG extenso não produzam respostas cortadas ou vazias.

## Requirements

### Requirement: Orçamento explícito de geração

O sistema SHALL enviar ao provedor de linguagem, em toda chamada de chat e streaming, opções explícitas de janela de contexto (`num_ctx`), limite de geração (`num_predict`) e modo de raciocínio (`think`), configuráveis por variáveis de ambiente, de modo que a janela configurada acomode o prompt enviado mais a resposta esperada.

#### Scenario: Requisição de chat com configuração padrão

- **WHEN** uma pergunta é enviada sem sobrescrever as variáveis de orçamento
- **THEN** a chamada ao provedor inclui `num_ctx`, `num_predict` e `think` explícitos, com `num_ctx` superior ao tamanho do prompt gerado

#### Scenario: Janela configurada por ambiente

- **WHEN** o administrador define `OLLAMA_NUM_CTX` e `OLLAMA_NUM_PREDICT` no ambiente e reinicia a API
- **THEN** a chamada ao provedor utiliza os valores configurados, prevalecendo sobre os padrões da aplicação e sobre o padrão do servidor Ollama

### Requirement: Limite do prompt recuperado

O sistema SHALL limitar o volume total de trechos recuperados incluídos no prompt ao orçamento de contexto disponível, preservando integralmente a persona, as instruções de resposta e a pergunta, mesmo quando `retrieval_k` e `chunk_size` do contexto forem elevados.

#### Scenario: Contexto com muitos chunks longos

- **WHEN** um contexto com `retrieval_k=12` e `chunk_size=6000` recebe uma pergunta
- **THEN** o prompt enviado ao modelo permanece dentro do orçamento de contexto configurado, sem ultrapassar a janela efetiva do provedor

#### Scenario: Orçamento insuficiente para a resposta

- **WHEN** a persona, as instruções e a pergunta sozinhas não deixam margem minima para geração dentro de `num_ctx`
- **THEN** a requisição é rejeitada com erro estruturado antes de chamar o modelo, sem expor detalhes internos

### Requirement: Detecção de geração incompleta

O sistema SHALL verificar o motivo de término informado pelo provedor (`done_reason`) e o conteúdo efetivo da resposta, tratando término por limite (`length`) ou resposta sem conteúdo como falha de geração, e SHALL reportar essa falha sem expor endereços, credenciais ou detalhes internos: erro JSON 502 em `/chat/ask` e encerramento com falha no streaming.

#### Scenario: Modelo atinge o limite de tokens

- **WHEN** o provedor encerra a geração com `done_reason: "length"` durante `/chat/ask` ou streaming
- **THEN** o sistema falha com erro 502 indicando que a resposta ficou incompleta (JSON em `/chat/ask`; interrupção do stream nos endpoints de streaming), sem devolver o texto cortado como resposta válida

#### Scenario: Modelo gera apenas raciocínio

- **WHEN** o provedor encerra com `done_reason: "stop"` mas o conteúdo da mensagem está vazio porque todo o orçamento foi consumido pelo raciocínio
- **THEN** o sistema trata a resposta como falha de geração e responde com erro estruturado 502