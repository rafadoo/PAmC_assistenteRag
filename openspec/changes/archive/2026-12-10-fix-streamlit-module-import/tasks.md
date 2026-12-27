# Tasks

## 1. Correção da importação

- [x] 1.1 Adicionar, dentro de `render_shell()` em `frontend/app.py` e antes dos imports de `frontend`, o ajuste de `sys.path` com a raiz do repositório, evitando duplicata; verificar que `AppTest.from_file("frontend/app.py")` executa sem `ModuleNotFoundError`.
- [x] 1.2 Criar o teste de regressão com `AppTest.from_file("frontend/app.py")` em `frontend/tests/test_shell.py`, afirmando ausência de exceção e presença do campo de token; verificar que o teste falha se o ajuste de `sys.path` for removido.

## 2. Documentação e validação

- [x] 2.1 Atualizar a seção "Frontend (Streamlit)" do `README.md` para declarar que nenhuma variável adicional é necessária ao importar o pacote; verificar que o comando documentado permanece correto.
- [x] 2.2 Rodar `./venv/bin/python -m pytest -q` com o novo teste de regressão e subir o Streamlit com `./venv/bin/streamlit run frontend/app.py --server.port 8502`; verificar suíte verde e página sem traceback de importação.
