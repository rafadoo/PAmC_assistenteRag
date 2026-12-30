# Spec Delta

## ADDED Requirements

### Requirement: Exibição integral do histórico da sessão

A aplicação SHALL exibir todas as mensagens devolvidas pela API para a sessão e o contexto selecionados, sem descartar mensagens antigas por um limite fixo de quantidade, e SHALL sinalizar falhas de conclusão do streaming sem apresentar texto parcial como resposta finalizada.

#### Scenario: Conversa com mais de vinte mensagens

- **WHEN** o histórico da sessão contém mais de 20 mensagens no contexto selecionado
- **THEN** todas as mensagens retornadas pela API são exibidas na ordem cronológica, sem corte das mais antigas

#### Scenario: Streaming interrompido por resposta incompleta

- **WHEN** a API reporta que a geração foi encerrada por limite ou falha durante o streaming
- **THEN** a aplicação exibe mensagem de erro legível, mantém o campo de pergunta disponível e não apresenta o fragmento recebido como resposta concluída
