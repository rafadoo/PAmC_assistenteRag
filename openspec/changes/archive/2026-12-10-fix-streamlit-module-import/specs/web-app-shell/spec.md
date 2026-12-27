# Spec Delta

## ADDED Requirements

### Requirement: Inicialização pelo comando documentado

A aplicação SHALL iniciar e renderizar a interface quando executada por `streamlit run frontend/app.py` a partir da raiz do repositório, sem exigir `PYTHONPATH` nem qualquer variável adicional.

#### Scenario: Execução padrão

- **WHEN** a interface é iniciada com o comando documentado a partir da raiz do repositório
- **THEN** os módulos do frontend são carregados e a tela é exibida sem erro de importação

#### Scenario: Execução do arquivo em testes

- **WHEN** o arquivo `frontend/app.py` é executado diretamente por um teste
- **THEN** a importação do pacote `frontend` é resolvida sem `ModuleNotFoundError`
