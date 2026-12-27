# Diretrizes do Projeto (SDD + OpenCode)

- Interaja sempre em português.

## Ambiente Python (venv)
- Sempre execute scripts, testes e instalações de pacotes utilizando o ambiente virtual local localizado em `./venv/bin/python` e `./venv/bin/pip`.
- Nunca instale dependências no Python global do sistema.

## Fluxo Spec-Driven Development (SDD)
- Nunca implemente novas funcionalidades diretamente nos arquivos `.py` sem uma especificação aprovada em `openspec/changes/`.
- Ao receber um pedido de nova feature ou alteração estrutural, siga estritamente esta ordem:
  1. Gere a proposta e os requisitos (`proposal.md`, `spec.md` e `tasks.md`) dentro de `openspec/changes/<nome-da-feature>/`.
  2. Pare e aguarde minha aprovação explícita da especificação.
  3. Somente após aprovação, implemente o código seguindo o `tasks.md` e valide os resultados com `./venv/bin/pytest`.

## Contexto Técnico Atual
- Backend: Python / FastAPI (`apiERP.py` e módulos refatorados).
- LLM e Embeddings: Ollama (`OLLAMA_HOST`, `nomic-embed-text`, modelos configuráveis).
- Banco e Vetores
- Áudio e Documentos: extração de texto e transcrição via Whisper.

## Convenções e Restrições
- Nunca exponha ou altere segredos, tokens ou arquivos `.env`.
- DDL destrutivo (`drop_all`/`create_all`) só é permitido na fixture de testes protegida (`tests/conftest.py`, com validação do alvo); operações destrutivas manuais exigem validação prévia do host/porta/banco de destino, sem expor credenciais em mensagens ou logs.
- Mantenha funções pequenas, tipagem explícita e tratamento de erro claro em endpoints e I/O.
- Ao mexer em rotas assíncronas ou chamadas externas (Ollama, banco, Whisper), evite bloquear o event loop sem necessidade.
- Sempre que alterar endpoints ou modelos de dados, indique quais testes ou verificações devem ser rodados.

## Estrutura Esperada
- `openspec/` — Especificações, decisões de arquitetura e critérios de aceite.
- `apiERP.py` — Camada de API, serviços e integração com banco/modelos.
- `tests/` — Testes automatizados e scripts de validação.
