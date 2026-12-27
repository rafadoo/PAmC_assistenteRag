# Proposal

## Why

A change `frontend-streamlit` foi aplicada e arquivada, mas o comando documentado para iniciar a interface falha: `streamlit run frontend/app.py` executa o script com `frontend/` como raiz de importação, então `from frontend import api_client` termina em `ModuleNotFoundError: No module named 'frontend'`. Os testes com `AppTest.from_function` não detectaram isso porque rodam a partir da raiz do repositório.

## What Changes

- Inserir a raiz do repositório no `sys.path` dentro de `render_shell()`, antes dos imports do pacote `frontend`, para que o comando documentado funcione sem `PYTHONPATH`.
- Adicionar teste de regressão com `AppTest.from_file("frontend/app.py")`, que reproduz a execução real do script.
- Revisar a documentação de execução do frontend para deixar explícito que nenhuma variável adicional é necessária.
- Nenhuma alteração no backend.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `web-app-shell`: acrescenta o requisito de que a interface inicie e renderize pelo comando documentado, sem configuração extra de `PYTHONPATH`.

## Impact

- Código: `frontend/app.py` e `frontend/tests/test_shell.py`.
- Documentação: `README.md` (seção "Frontend (Streamlit)").
- Validação: `./venv/bin/python -m pytest -q`, teste `AppTest.from_file` e subida real do Streamlit em porta alternativa.
