"""Erros de domínio com código HTTP e mensagem segura para o cliente."""


class AppError(Exception):
    """Erro tratado pelos handlers globais da API."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
