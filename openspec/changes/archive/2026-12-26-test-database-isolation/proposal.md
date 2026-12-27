# Proposal

## Why

Durante uma validação manual, um script auxiliar executou `drop_all()` contra o banco de produção porque definiu `DATABASE_URL` **depois** de importar `app.infra.db`, que congela o `engine` no import. O mesmo risco existe hoje no próprio `tests/conftest.py`: ele usa `setdefault("DATABASE_URL", ...)` antes de `drop_all()`/`create_all()`, portanto uma `DATABASE_URL` de produção exportada no shell faz o `pytest` apagar dados de produção. O README menciona `TEST_DATABASE_URL`, mas o código nunca a lê.

## What Changes

- Introduzir `TEST_DATABASE_URL` como variável dedicada à suíte de testes, lida e aplicada em `tests/conftest.py` **antes** de qualquer import de `app.infra.db`, sobrescrevendo `DATABASE_URL` no processo de teste.
- Adicionar um guard obrigatório que verifica o alvo do `engine` antes de qualquer `drop_all()`/`create_all()`, abortando sem executar DDL quando o banco não for explicitamente de teste e sem expor credenciais em mensagens ou logs.
- Adicionar teste de regressão que comprova que o guard bloqueia um alvo de produção sem tocá-lo.
- Alinhar `README.md` com `TEST_DATABASE_URL` e o procedimento de banco de testes.
- Registrar em `AGENTS.md` a regra que proíbe DDL destrutivo fora da fixture de testes protegida e exige validação do alvo antes de operações destrutivas.
- Fora de escopo: backup automatizado, separação de papéis do PostgreSQL e script versionado para validações manuais.

## Capabilities

### New Capabilities

- `test-database-isolation`: isolamento do banco de testes e bloqueio de operações destrutivas contra alvos que não sejam de teste.

### Modified Capabilities

- Nenhuma.

## Impact

- Código e testes: `tests/conftest.py` e novo teste de regressão em `tests/`.
- Documentação: `README.md` (seção de testes) e `AGENTS.md` (convenções e restrições).
- Comportamento: `pytest` passa a falhar com erro explícito se configurado contra banco não identificado como de teste, em vez de apagar tabelas; nenhuma rota, schema de produção ou configuração de runtime da API muda.
