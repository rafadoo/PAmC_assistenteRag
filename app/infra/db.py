"""Engine, sessões e modelo base do PostgreSQL."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


class Base(DeclarativeBase):
    """Base declarativa compartilhada pelos modelos e pelo Alembic."""


def get_db() -> Iterator[Session]:
    """Fornece uma sessão por requisição."""
    with SessionLocal() as session:
        yield session


def database_is_available() -> bool:
    """Verifica conectividade sem revelar detalhes da conexão."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
