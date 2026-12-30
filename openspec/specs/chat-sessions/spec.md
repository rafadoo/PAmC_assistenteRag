# chat-sessions Specification

## Purpose

Define o comportamento das interações de chat, incluindo montagem do prompt por contexto, streaming, histórico e cache persistentes, garantindo que sessões de domínios diferentes não compartilhem estado.

## Requirements

### Requirement: Resposta com RAG por contexto

O sistema SHALL responder às perguntas usando o `system_prompt` do contexto resolvido e apenas os trechos recuperados da base daquele contexto, informando `context_id` na resposta sem quebrar clientes que esperam apenas `session_id` e `answer`.

#### Scenario: Pergunta respondida com base no contexto

- **WHEN** uma pergunta é enviada ao contexto `specs-sdd`
- **THEN** o prompt usa a persona de Specs SDD e os trechos recuperados são exclusivamente daquele contexto

#### Scenario: Base vazia

- **WHEN** o contexto não possui documentos indexados
- **THEN** o sistema responde informando que não há base de conhecimento disponível, sem inventar conteúdo

### Requirement: Histórico persistente por sessão e contexto

O sistema SHALL registrar mensagens de usuário e assistente em armazenamento durável, identificadas pela tupla (`context_id`, `session_id`), e devolvê-las em ordem cronológica.

#### Scenario: Registro e consulta

- **WHEN** uma pergunta e sua resposta são concluídas
- **THEN** ambas aparecem em `/chat/history/{session_id}` na ordem em que ocorreram

#### Scenario: Isolamento de sessões

- **WHEN** a mesma `session_id` é usada em contextos diferentes
- **THEN** cada contexto retorna apenas as mensagens da própria sessão

#### Scenario: sobrevivência a reinício

- **WHEN** a aplicação é reiniciada
- **THEN** o histórico das sessões anteriores continua disponível

### Requirement: Cache persistente de respostas

O sistema SHALL manter cache durável de respostas com chave composta por `context_id`, `session_id`, pergunta normalizada, modelo, versão da base documental do contexto e versão do prompt, evitando nova chamada ao modelo em repetição exata e não reaproveitando respostas geradas sob prompt anterior.

#### Scenario: Pergunta repetida

- **WHEN** a mesma pergunta é enviada novamente no mesmo contexto, sessão e modelo sem alteração da base
- **THEN** a resposta anterior é devolvida sem nova chamada ao Ollama

#### Scenario: Base alterada

- **WHEN** um documento do contexto é adicionado, atualizado ou removido
- **THEN** a versão da base muda e a pergunta repetida é respondida com o novo conteúdo

#### Scenario: Prompt de formatação alterado

- **WHEN** a diretriz de formatação do prompt muda sem alterar documentos
- **THEN** a versão do prompt muda e a pergunta repetida é respondida com o novo prompt, sem reutilizar resposta em cache

### Requirement: Streaming em tempo real

Os endpoints `/chat/ask-stream` e `/chat/ask-stream-sse` SHALL emitir tokens progressivamente, usar o mesmo RAG e persona de `/chat/ask`, preservar integralmente o conteúdo de cada token (incluindo quebras de linha) e registrar o histórico ao concluir, sem bloquear o processamento de outras requisições.

#### Scenario: Streaming de texto

- **WHEN** um cliente consome `/chat/ask-stream`
- **THEN** tokens são recebidos progressivamente e o histórico da sessão é atualizado ao final

#### Scenario: Streaming SSE

- **WHEN** um cliente consome `/chat/ask-stream-sse`
- **THEN** cada token é entregue como string JSON codificada no formato `data: <json>\n\n`, preservando quebras de linha e espaços, e a resposta usa a persona e os documentos do contexto

#### Scenario: Concorrência durante streaming

- **WHEN** um streaming está em andamento e outra requisição chega
- **THEN** a segunda requisição é processada sem esperar o término da primeira

### Requirement: Tratamento de falhas externas

O sistema SHALL aplicar timeout configurável às chamadas ao modelo e SHALL responder com erro estruturado quando o modelo estiver indisponível, sem devolver exceções internas ao cliente.

#### Scenario: Modelo indisponível

- **WHEN** o Ollama não responde dentro do timeout
- **THEN** o sistema responde com 504 e mensagem genérica, sem detalhar endereços internos

### Requirement: Integridade da resposta persistida

O sistema SHALL gravar mensagens de assistente e entradas de cache somente quando a geração concluir com motivo `stop` e conteúdo não vazio; quando a geração terminar por limite, timeout, desconexão ou falha do provedor, o sistema SHALL abortar com erro estruturado e SHALL não persistir texto parcial ou vazio no histórico nem no cache.

#### Scenario: Resposta cortada por limite não é persistida

- **WHEN** o provedor encerra a geração com `done_reason: "length"` em `/chat/ask` ou em `/chat/ask-stream-sse`
- **THEN** a requisição falha com erro 502 (JSON em `/chat/ask`; interrupção do stream nos endpoints de streaming) e nenhuma mensagem de assistente truncada é inserida no histórico

#### Scenario: Streaming interrompido por timeout não é persistido

- **WHEN** a leitura do streaming ao provedor excede o timeout após alguns tokens terem sido emitidos
- **THEN** o cliente recebe erro 504 e o histórico da sessão permanece sem a resposta parcial

#### Scenario: Resposta completa é persistida

- **WHEN** o provedor encerra com `done_reason: "stop"` e conteúdo não vazio
- **THEN** o texto integral é exibido no streaming e gravado no histórico, mantendo paridade entre ambos
