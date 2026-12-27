# Spec Delta

## MODIFIED Requirements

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
