"""Entrypoint de compatibilidade da aplicação.

A implementação está organizada em `app/`; este arquivo preserva o nome de
importação e o comando de execução usados anteriormente.
"""

from app.main import app

__all__ = ["app"]


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("apiERP:app", host="0.0.0.0", port=8000)
