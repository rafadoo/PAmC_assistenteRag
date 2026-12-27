# test-database-isolation Specification

## Purpose

Garante que a suíte de testes utilize exclusivamente um banco de testes isolado e que operações destrutivas de schema sejam bloqueadas antes de atingir um banco de produção, evitando perda de dados por configuração de ambiente ou ordem de importação.

## Requirements

### Requirement: Configuração dedicada do banco de testes

A suíte de testes SHALL obter o banco de testes de `TEST_DATABASE_URL` (ou de um padrão local reservado a testes quando não definida) e SHALL aplicar essa configuração antes de inicializar qualquer engine ou conexão, sobrescrevendo `DATABASE_URL` do ambiente no processo de teste.

#### Scenario: Ambiente com DATABASE_URL de produção

- **WHEN** `DATABASE_URL` aponta para o banco de produção e `TEST_DATABASE_URL` não está configurada
- **THEN** a suíte de testes conecta-se ao banco de testes padrão e não abre conexão com o banco de produção

#### Scenario: TEST_DATABASE_URL configurada explicitamente

- **WHEN** `TEST_DATABASE_URL` aponta para um banco de testes válido
- **THEN** a suíte de testes utiliza esse banco para criar e limpar o schema

### Requirement: Bloqueio de DDL destrutivo fora de alvo de teste

Antes de limpar ou recriar o schema, o sistema SHALL confirmar que o banco alvo é um banco de testes identificado pelo nome terminado em `_test` ou por host/porta reservados a testes, e SHALL abortar sem executar qualquer DDL destrutivo quando essa condição não for satisfeita, sem expor credenciais ou a string completa de conexão na mensagem de erro.

#### Scenario: Alvo de produção detectado

- **WHEN** a rotina de preparação do banco de testes aponta para um banco que não é de teste
- **THEN** a execução é abortada antes de qualquer `DROP` ou `CREATE`, sem modificar o banco alvo e sem incluir credenciais na mensagem de erro

#### Scenario: Alvo de teste confirmado

- **WHEN** a rotina de preparação aponta para um banco identificado como de teste
- **THEN** o schema é limpo e recriado normalmente e a suíte executa
