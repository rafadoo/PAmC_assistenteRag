# Procedimento de rollback — migração pgvector

Aplicável enquanto os arquivos `db_docs/` e o histórico de versões anterior do
código estiverem disponíveis.

1. Parar a aplicação e impedir novas requisições.
2. Restaurar `apiERP.py`, `requirements.txt` e o pacote `app/` da versão anterior
   ao commit de `multi-context-assistants-pgvector`.
3. Instalar as dependências restauradas no ambiente virtual local:
   `./venv/bin/pip install -r requirements.txt`.
4. Confirmar que `db_docs/` e `uploaded_files/` estão intactos (o cutover não
   apaga esses diretórios; eles são mantidos como backup somente leitura).
5. Reativar o banco vetorial antigo (Chroma) e reiniciar a API.
6. Se necessário, reverter o schema PostgreSQL com
   `DATABASE_URL=<url> ./venv/bin/alembic downgrade base`.
7. Validar `/health`, `/docs/list` e uma pergunta em `/chat/ask`.
8. Registrar o motivo do rollback antes de tentar nova migração. Os registros em
   `migration_records` permitem reexecutar a importação sem duplicar documentos.
