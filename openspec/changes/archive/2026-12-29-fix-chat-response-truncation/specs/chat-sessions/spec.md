# Spec Delta

## ADDED Requirements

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
