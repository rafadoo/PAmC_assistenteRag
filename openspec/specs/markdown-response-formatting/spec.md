# markdown-response-formatting Specification

## Purpose

Define como a resposta da LLM é formatada em Markdown e transportada integralmente do modelo até a renderização no frontend, preservando quebras de linha, blocos e referências de origem sem perda de conteúdo no streaming.

## Requirements

### Requirement: Formatação Markdown da resposta

O sistema SHALL instruir o modelo a responder em Markdown estruturado — usando títulos, listas, negrito e blocos de código quando fizer sentido — sem flexibilizar a restrição de responder apenas com base nos trechos recuperados, e SHALL incluir título e página de origem dos trechos no prompt quando disponíveis.

#### Scenario: Pergunta sobre documento indexado

- **WHEN** uma pergunta é enviada a um contexto com documentos indexados
- **THEN** o prompt enviado ao modelo contém a diretriz de formatação Markdown e as referências de título e página dos trechos recuperados

### Requirement: Transporte integral de tokens no streaming

O endpoint `/chat/ask-stream-sse` SHALL codificar cada token como string JSON válida no campo `data:` de cada evento, e o cliente SHALL decodificar essa string, preservando integralmente quebras de linha, retorno de carro, espaços e caracteres Unicode; `/chat/ask-stream` SHALL declarar `text/markdown; charset=utf-8`.

#### Scenario: Token contendo quebras de linha e Markdown

- **WHEN** o modelo emite um token como `"## Resumo\n\n- **Ponto**"` durante um streaming SSE
- **THEN** o cliente recebe exatamente esse token, sem descartar linhas nem perder a estrutura Markdown

#### Scenario: Token com espaços e caracteres especiais

- **WHEN** o modelo emite tokens com espaços à direita, aspas ou acentuação
- **THEN** o conteúdo reconstruído pelo cliente é idêntico ao conteúdo emitido pelo modelo
