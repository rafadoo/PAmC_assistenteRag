# model-selection Specification

## Purpose

Define como o modelo efetivo enviado ao provedor de linguagem é escolhido a partir da configuração de ambiente, da requisição e do contexto, garantindo que a alteração de `OLLAMA_MODEL` produza efeito previsível nas interações de chat e streaming.

## Requirements

### Requirement: Precedência do modelo de resposta

Para `/chat/ask`, `/chat/ask-stream` e `/chat/ask-stream-sse`, o sistema SHALL resolver o modelo efetivo na seguinte ordem de precedência: `model` informado na requisição, `OLLAMA_MODEL` configurado no ambiente, `model` persistido no contexto.

#### Scenario: Configuração de ambiente prevalece sobre o contexto

- **WHEN** uma requisição de chat ou streaming é enviada sem `model` e `OLLAMA_MODEL` é alterado no ambiente
- **THEN** o modelo enviado ao Ollama é o novo valor de `OLLAMA_MODEL`, mesmo que o contexto possua outro `model` persistido

#### Scenario: Modelo explícito na requisição

- **WHEN** uma requisição informa `model` explicitamente
- **THEN** o modelo enviado ao Ollama é o valor informado, prevalecendo sobre `OLLAMA_MODEL` e sobre o `model` do contexto

#### Scenario: Ausência de configuração de ambiente

- **WHEN** `OLLAMA_MODEL` não está configurado e a requisição não informa `model`
- **THEN** o sistema usa o `model` persistido no contexto como fallback

### Requirement: Coerência do modelo padrão reportado

O modelo padrão informado por `/health` SHALL corresponder ao modelo efetivamente usado nas requisições que não informam `model`.

#### Scenario: Verificação do modelo padrão

- **WHEN** um cliente consulta `/health` e envia uma pergunta sem `model` após alterar `OLLAMA_MODEL`
- **THEN** o campo `default_model` de `/health` e o modelo enviado ao Ollama são idênticos
