# Design

## Context

A API já expõe `/contexts`, `/docs/*` e `/chat/*` com autenticação Bearer, conforme `README.md` e os routers atuais. Não há frontend: a interação ocorre por `curl` ou Swagger. O objetivo é um cliente Streamlit separado, sem alterar o backend; a comunicação será feita pelo servidor Streamlit, então CORS não é necessário. Veja `proposal.md` para a motivação e `specs/` para o contrato observável.

## Goals / Non-Goals

**Goals:**
- Oferecer chat com streaming, gestão documental e administração de contextos em uma única aplicação.
- Centralizar chamadas HTTP e tratamento de erro em um cliente comum.
- Permitir que o usuário informe o token uma vez e o reutilize, inclusive após recarregar a página.
- Manter o backend intacto e instalar dependências apenas no venv local.

**Non-Goals:**
- Login com usuário e senha ou RBAC no frontend.
- Servir o Streamlit dentro do FastAPI ou alterar portas do backend.
- Persistir estado da conversa no servidor do frontend.
- Alterações de schema ou de endpoints existentes.

## Decisions

### 1. Streamlit com navegação única

Usar uma aplicação Streamlit com navegação entre Chat, Documentos e Contextos, em vez de múltiplos processos ou um framework SPA com build.

- **Rationale**: o escopo é um cliente interno leve; Streamlit já fornece widgets de upload, estado de sessão e streaming de texto.
- **Alternatives**: React/Vite (rejeitado: exigiria build, CORS e gestão de estado assíncrona); HTML puro (rejeitado: pouca estrutura para streaming e formulários).

### 2. Cliente HTTP único

Implementar um módulo de cliente com funções tipadas por domínio, cabeçalho Bearer e conversão centralizada de respostas de erro em mensagens legíveis.

- **Rationale**: evita duplicar tratamento de 401/4xx/5xx nas três áreas e facilita testes com transporte simulado.
- **Alternatives**: chamadas diretas em cada página (rejeitado: divergência de erro e retry).

### 3. Autenticação e persistência do token

Token informado em campo de senha, mantido no estado da sessão e restaurado por um componente mínimo que lê/escreve `localStorage`. Se o componente não estiver disponível, a aplicação funciona apenas com o estado da sessão e avisa o usuário.

- **Rationale**: atende à decisão do usuário sem variáveis de build nem segredos no código.
- **Alternatives**: token embutido no bundle (rejeitado: menos seguro); login no backend (fora de escopo).
- **Trade-off**: token no navegador depende da confiança no ambiente; risco aceito.

### 4. Streaming SSE

Consumir `/chat/ask-stream-sse` com leitura incremental das linhas `data: <token>` e entregar os tokens progressivamente à interface.

- **Rationale**: o formato SSE já delimita tokens e é o endpoint preparado para isso.
- **Alternatives**: `/chat/ask-stream` (rejeitado: texto contínuo sem delimitador explícito); `/chat/ask` (rejeitado: sem progressão).

### 5. Upload e limites

Usar o seletor de arquivos da própria interface com as extensões aceitas pela API e submeter título, tags e contexto junto do arquivo.

- **Rationale**: o backend já valida extensão, tamanho e sanitização; o frontend apenas reflete essas restrições e exibe o erro retornado.
- **Alternatives**: pré-validação estrita no frontend (rejeitada: duplicaria regras e poderia divergir).

### 6. Estrutura e dependências

```
frontend/
  app.py                  # entrada e navegação
  api_client.py           # chamadas e erros
  components/token_storage/
  pages/                  # chat, documentos, contextos
  requirements.txt        # streamlit>=1.40,<2 e httpx
```

Instalação no mesmo venv: `./venv/bin/pip install -r frontend/requirements.txt`. Execução: `./venv/bin/streamlit run frontend/app.py --server.port 8501`.

### 7. Configuração

`API_BASE_URL` define o endereço da API, com padrão `http://127.0.0.1:8000`. Nenhuma outra variável é necessária no frontend; o token vem da interface.

## Risks / Trade-offs

- [Streamlit reruns a cada interação] → estado concentrado no estado da sessão; chamadas de API em callbacks explícitos.
- [Persistência via `localStorage`] → bridge mínimo pode falhar em navegadores restritivos; degradar para estado da sessão com aviso.
- [Token armazenado no navegador] → risco de XSS aceito por decisão do usuário; nunca embutir valor no código.
- [Streaming dentro do script] → o fluxo pode bloquear a renderização, mas não o servidor; usar gerador incremental.
- [Histórico extenso] → exibir apenas as mensagens mais recentes, com opção de recarregar.
- [Ausência de CORS] → chamadas são server-side; o navegador fala apenas com o Streamlit.

## Migration Plan

1. Criar a estrutura `frontend/` e instalar dependências no venv.
2. Implementar `api_client.py` e o componente de persistência do token.
3. Implementar as três áreas e validar com transporte HTTP simulado e testes de smoke.
4. Executar API e Streamlit localmente e conferir o checklist manual das três áreas.
5. Atualizar `README.md` com o comando de inicialização do frontend.

## Open Questions

- O Streamlit será servido na porta padrão `8501`; expor em produção junto com a API fica fora desta change.
