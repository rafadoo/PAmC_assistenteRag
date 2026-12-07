"""Aplicação FastAPI: routers, handlers globais e inicialização."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.errors import AppError
from app.routers import chat, contexts, docs, system
from app.services.contexts import seed_contexts

logger = logging.getLogger("app")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await run_in_threadpool(seed_contexts)
    yield


app = FastAPI(
    title="Multi-context AI Assistant API",
    version="2.0.0",
    description="API de chat e RAG com assistentes por contexto e pgvector.",
    lifespan=lifespan,
)


@app.exception_handler(AppError)
async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    erros = [
        {"loc": list(item.get("loc", ())), "msg": str(item.get("msg", ""))}
        for item in exc.errors()
    ]
    return JSONResponse(
        status_code=400, content={"detail": "Requisição inválida", "errors": erros}
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "Erro na requisição"
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Erro não tratado: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500, content={"detail": "Erro interno do servidor"}
    )


app.include_router(system.router)
app.include_router(contexts.router)
app.include_router(docs.router)
app.include_router(chat.router)
