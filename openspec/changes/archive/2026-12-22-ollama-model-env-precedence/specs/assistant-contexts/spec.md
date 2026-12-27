# Spec Delta

## MODIFIED Requirements

### Requirement: Seed de contextos iniciais

O sistema SHALL criar, de forma idempotente, os contextos iniciais `erp`, `specs-sdd`, `estudos`, `suporte` e `audio-reunioes`, cada um com persona própria e modelo inicial herdado de `OLLAMA_MODEL`, sem fixar um nome de modelo hardcoded.

#### Scenario: Inicialização em banco vazio

- **WHEN** a aplicação é inicializada pela primeira vez com `OLLAMA_MODEL` configurado
- **THEN** os cinco contextos iniciais existem com o modelo igual a `OLLAMA_MODEL` e o contexto `erp` está marcado como padrão

#### Scenario: Inicialização repetida

- **WHEN** a inicialização é executada novamente
- **THEN** nenhum contexto é duplicado e configurações já personalizadas são preservadas
