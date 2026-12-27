# Tasks

## 1. Setup e cliente HTTP

- [x] 1.1 Criar `frontend/app.py`, `frontend/api_client.py`, `frontend/components/token_storage/`, `frontend/pages/` e `frontend/requirements.txt`; verificar que `./venv/bin/python -c "import streamlit, httpx"` termina sem erro.
- [x] 1.2 Instalar as dependências no venv com `./venv/bin/pip install -r frontend/requirements.txt`; verificar que `./venv/bin/streamlit version` é executado.
- [x] 1.3 Implementar `API_BASE_URL` com padrão local e cliente HTTP com cabeçalho Bearer e conversão de erros; verificar teste com `httpx.MockTransport` cobrindo 401, 404 e 500.

## 2. Shell e autenticação

- [x] 2.1 Implementar campo de token, estado da sessão e navegação entre Chat, Documentos e Contextos; verificar com `AppTest` que o campo e as três áreas são exibidos.
- [x] 2.2 Implementar persistência do token no navegador via componente customizado, com fallback para estado da sessão e aviso; verificar recarga manual sem digitar o token novamente e aviso no fallback.
- [x] 2.3 Implementar descarte do token em 401 e mensagens legíveis para 4xx/5xx; verificar teste do cliente e `AppTest` sem rastro de execução na tela.

## 3. Chat

- [x] 3.1 Implementar seletor de contextos e campos de sessão/usuário com `erp` como padrão; verificar que a lista vem de `/contexts` e que o padrão é aplicado.
- [x] 3.2 Implementar consumo de `/chat/ask-stream-sse` com exibição progressiva dos tokens; verificar com resposta SSE simulada que o texto completo é exibido ao final.
- [x] 3.3 Implementar leitura de `/chat/history/{session_id}` escopada ao contexto; verificar com mocks que a troca de contexto exibe apenas as mensagens daquele contexto.

## 4. Documentos

- [x] 4.1 Implementar upload textual e de arquivos com título, tags e contexto; verificar com mocks que o `doc_id` retornado é exibido e que erros de formato aparecem na tela.
- [x] 4.2 Implementar listagem paginada, filtro por tags e contagem do contexto; verificar com mocks que página, filtro e `count_by_tag` são atualizados juntos.
- [x] 4.3 Implementar busca com `query`, `k` e contexto, exibindo score e trecho; verificar com mocks o estado vazio e o estado com resultados.
- [x] 4.4 Implementar edição de título/tags, remoção com confirmação e download de arquivo; verificar com mocks que cancelar não altera o documento e que confirmar o remove da lista e da contagem.

## 5. Contextos

- [x] 5.1 Implementar listagem, criação e edição de contextos com persona, modelo e parâmetros; verificar com mocks que um slug duplicado exibe o erro 409 sem alterar o registro.
- [x] 5.2 Implementar remoção lógica com confirmação e bloqueio do contexto padrão; verificar com mocks que `erp` não pode ser removido e que os demais saem da lista de ativos.

## 6. Validação final

- [x] 6.1 Executar `./venv/bin/python -m pytest -q` com os testes do cliente e smoke do Streamlit; verificar que a suíte termina verde.
- [x] 6.2 Subir a API e `./venv/bin/streamlit run frontend/app.py --server.port 8501` e executar checklist manual de chat, upload, listagem, busca, edição, download e admin de contextos; verificar isolamento entre `erp` e `specs-sdd` e nenhum 500.
- [x] 6.3 Documentar no `README.md` a instalação, a configuração de `API_BASE_URL`, o token e o comando de inicialização do frontend; verificar que os comandos copiados do README executam.
