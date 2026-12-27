# Design

## Context

O frontend Streamlit foi entregue e arquivado, mas `streamlit run frontend/app.py` falha ao abrir a página: o runner do Streamlit usa `frontend/` como raiz de importação e `from frontend import api_client` não é resolvido. Os testes atuais usam `AppTest.from_function`, que herda o `sys.path` do pytest e por isso não reproduzem a falha. Veja `proposal.md` para a motivação.

## Goals / Non-Goals

**Goals:**
- Fazer o comando documentado funcionar sem variáveis extras.
- Criar teste que reproduza a execução real do arquivo.
- Manter o comportamento da interface inalterado.

**Non-Goals:**
- Reorganizar o pacote `frontend/` ou renomear módulos.
- Alterar o backend, dependências ou configuração de autenticação.
- Mudar a forma como `AppTest.from_function` é usado nos testes existentes.

## Decisions

### 1. Ajuste de `sys.path` dentro de `render_shell()`

Inserir a raiz do repositório (`Path(__file__).resolve().parents[1]`) no início de `sys.path` antes dos imports do pacote `frontend`.

- **Rationale**: é uma correção local, independe do diretório atual e funciona tanto no runner do Streamlit quanto em `AppTest.from_file`.
- **Alternatives**:
  - Exigir `PYTHONPATH=$PWD` no comando: rejeitado porque depende de o usuário lembrar da variável e o README já documenta o comando sem ela.
  - Usar `python -m streamlit run ...`: rejeitado como solução única porque ainda depende do comportamento do `sys.path` do runner.
  - Converter imports para relativos (`from api_client import ...`): rejeitado porque exigiria mudanças em todas as páginas e quebraria `AppTest.from_function`.
- O ajuste fica **dentro da função** porque o `AppTest.from_function` executa apenas o corpo da função, sem os imports globais do módulo.

### 2. Teste de regressão

Adicionar um teste com `AppTest.from_file("frontend/app.py")`, que executa o arquivo como o Streamlit faz, e afirmar que não há `ModuleNotFoundError`.

- **Rationale**: este é o único teste que reproduz a condição real de importação.
- **Alternatives**: ampliar os testes `from_function` (rejeitado: não detectam o problema).

### 3. Documentação

Manter o comando do README e acrescentar uma frase de que nenhuma variável adicional é necessária para importar o pacote.

## Risks / Trade-offs

- [Inserir a raiz no `sys.path` em runtime] → usar verificação de duplicata antes de inserir; impacto limitado ao processo do Streamlit.
- [Porta 8501 ocupada no ambiente de validação] → usar porta alternativa (8502) na verificação manual.
- [Teste `from_file` carrega o script completo] → pode exigir ajuste no `st.set_page_config` entre execuções; usar uma única execução por teste.

## Migration Plan

Não há migração de dados nem mudança de schema. A correção é substituída junto com a próxima implantação do frontend.

## Open Questions

Nenhuma.
