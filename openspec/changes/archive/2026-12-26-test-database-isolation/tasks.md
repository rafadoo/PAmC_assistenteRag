# Tasks

## 1. Isolamento do banco de testes e guard de DDL

- [x] 1.1 Alterar `tests/conftest.py` para ler `TEST_DATABASE_URL` (com fallback para `postgresql+psycopg://test@127.0.0.1:55432/fastapi_chat_test`) e sobrescrever `os.environ["DATABASE_URL"]` **antes** de qualquer import de `apiERP`, `app.config` ou `app.infra.db`; verificar que `app.infra.db.engine.url` aponta para o banco de testes mesmo quando `DATABASE_URL` de produção está exportada.
- [x] 1.2 Implementar `assert_test_database(engine)` em `tests/conftest.py` e chamá-la no início de `db_session` antes de `drop_all()`/`create_all()`, aceitando apenas host local e (porta `55432` ou nome terminado em `_test`), abortando sem executar DDL e sem incluir credenciais na mensagem de erro.
- [x] 1.3 Adicionar `tests/test_database_isolation.py` verificando que o guard bloqueia uma URL de produção com senha antes de qualquer `drop_all` e sem expor a senha, e que aceita a URL local de teste; validar com `./venv/bin/pytest tests/test_database_isolation.py -q`.

## 2. Documentação e validação integrada

- [x] 2.1 Atualizar a seção "Testes" de `README.md` para documentar `TEST_DATABASE_URL`, o fallback local na porta 55432 e o guard de alvo, removendo a referência que sugere configurar `DATABASE_URL` para testes; verificar que o texto está coerente com o comportamento implementado.
- [x] 2.2 Registrar em `AGENTS.md` (Convenções e Restrições) a regra de que DDL destrutivo só é permitido na fixture de testes protegida e que operações destrutivas manuais exigem validação prévia do alvo sem expor credenciais; verificar a redação no arquivo.
- [x] 2.3 Executar `./venv/bin/pytest -q` completo e confirmar manualmente que configurar `TEST_DATABASE_URL` para um host remoto ou banco sem sufixo `_test` fora da porta 55432 falha antes de qualquer DDL contra o alvo.
