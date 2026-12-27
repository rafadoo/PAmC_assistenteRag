# Design

## Context

`app/config.py` mantém `get_settings()` em cache (`@lru_cache`) e `app/infra/db.py:13` executa `settings = get_settings()` no import, congelando o `engine` no primeiro carregamento. Em `tests/conftest.py`, `os.environ.setdefault("DATABASE_URL", "...55432/fastapi_chat_test")` não sobrescreve uma `DATABASE_URL` já exportada, e o fixture `db_session` chama `drop_all()`/`create_all()` sem verificar o alvo. Foi essa combinação — ordem de importação em script auxiliar e ausência de guard — que permitiu executar `drop_all()` contra o banco de produção. O `README.md` já cita `TEST_DATABASE_URL`, mas o código nunca a consome.

## Goals / Non-Goals

**Goals:**
- Impedir que `pytest` herde `DATABASE_URL` de produção e apague dados do banco real.
- Bloquear qualquer limpeza/recriação de schema quando o alvo não for reconhecido como banco de testes local.
- Deixar explícita nas diretrizes do projeto a restrição a DDL destrutivo fora da fixture protegida.

**Non-Goals:**
- Backup automatizado ou recuperação de desastres do banco de produção.
- Separação de papéis/permissões no PostgreSQL.
- Script versionado para validações manuais ou mudança na configuração de runtime da API.
- Recuperação dos dados já perdidos no incidente anterior.

## Decisions

### 1. `TEST_DATABASE_URL` aplicada antes de qualquer import de `app.infra.db`

No topo de `tests/conftest.py`, antes de importar `apiERP`, `app.config` ou `app.infra.db`, definir:
`os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or "postgresql+psycopg://test@127.0.0.1:55432/fastapi_chat_test"`.

- **Alternativa considerada**: manter `setdefault` e apenas documentar `TEST_DATABASE_URL`. Rejeitada porque herda silenciosamente a `DATABASE_URL` do shell e reproduz o incidente.
- **Alternativa considerada**: fazer `app/infra/db.py` ler `TEST_DATABASE_URL`. Rejeitada porque acopla código de produção a uma variável exclusiva de testes.

### 2. Guard de alvo antes de DDL destrutivo

Introduzir `assert_test_database(engine)` chamada no início de `db_session` (antes de `drop_all`/`create_all`). O guard aceita apenas alvos com **host local** (`127.0.0.1` ou `localhost`) **e** (`porta == 55432` **ou** `database` terminado em `_test`); caso contrário levanta `RuntimeError` antes de qualquer execução de DDL. A mensagem inclui somente host, porta e nome do banco — nunca usuário ou senha — e pode reutilizar a máscara de `Settings.safe_database_url`.

- **Alternativa considerada**: confiar apenas no sufixo `_test` no nome do banco. Rejeitada porque um banco `*_test` em host remoto ainda poderia ser um banco valioso; exigir host local fecha essa brecha.
- **Alternativa considerada**: exigir `PYTEST_CURRENT_TEST` como única condição. Rejeitada porque não verifica para onde o `engine` aponta de fato.

### 3. Teste de regressão do guard

Adicionar teste que constrói uma URL de produção fictícia (com senha deliberada), invoca o guard e verifica que: (a) a exceção é levantada antes de qualquer `drop_all`, e (b) a senha não aparece na mensagem. Testar também que uma URL local de teste (`127.0.0.1:55432/fastapi_chat_test`) é aceita.

### 4. Documentação

Alinhar a seção "Testes" do `README.md` com `TEST_DATABASE_URL` e registrar em `AGENTS.md` a regra: DDL destrutivo somente na fixture de testes protegida; qualquer operação destrutiva manual exige validação prévia do alvo.

## Risks / Trade-offs

- **[Trade-off] `TEST_DATABASE_URL` customizada fora da porta 55432 é aceita apenas se o nome terminar em `_test` e o host for local** → Mitigação: documentar o requisito no README; bancos remotos nunca são aceitos pelo guard.
- **[Risco] Scripts ad-hoc executados fora do `pytest` ainda podem apagar produção, pois o guard protege a fixture de testes e não o engine da API** → Mitigação parcial: a regra em `AGENTS.md` torna explícita a exigência de validar o alvo; proteção estrutural (backups e papéis de banco) fica fora de escopo e pode ser proposta separadamente.
- **[Risco] Mensagem de erro com nome do banco/host pode revelar topologia interna em logs de CI** → Mitigação: incluir apenas host, porta e nome do banco, sem credenciais ou string de conexão completa.

## Migration Plan

1. Aplicar as alterações em `tests/conftest.py`, novo teste de regressão, `README.md` e `AGENTS.md`.
2. Executar `./venv/bin/pytest -q` com o banco de testes padrão (55432).
3. Validar o guard configurando `TEST_DATABASE_URL` para um host/banco de produção fictício e confirmar falha antes de qualquer DDL, sem conexão ao alvo.
4. Rollback: reverter os arquivos alterados; nenhuma migração de schema ou dado é modificada por esta change.
