"""Modelos de requisição e resposta da API."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ContextCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    system_prompt: str = Field(min_length=1)
    model: str | None = None
    is_active: bool = True
    retrieval_k: int = Field(default=3, ge=1, le=50)
    chunk_size: int = Field(default=1000, ge=100)
    chunk_overlap: int = Field(default=150, ge=0)


class ContextUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    system_prompt: str | None = None
    model: str | None = None
    is_active: bool | None = None
    retrieval_k: int | None = Field(default=None, ge=1, le=50)
    chunk_size: int | None = Field(default=None, ge=100)
    chunk_overlap: int | None = Field(default=None, ge=0)


class ContextResponse(ORMModel):
    id: UUID
    slug: str
    name: str
    system_prompt: str
    model: str
    is_default: bool
    is_active: bool
    retrieval_k: int
    chunk_size: int
    chunk_overlap: int
    corpus_version: int
    created_at: datetime
    updated_at: datetime


class AskRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=255)
    user_id: str = Field(min_length=1, max_length=255)
    question: str = Field(min_length=1)
    model: str | None = None
    context_id: str | None = None


class AskResponse(BaseModel):
    session_id: str
    answer: str
    context_id: str = "erp"


class MessageResponse(ORMModel):
    role: str
    text: str
    created_at: datetime


class HistoryResponse(BaseModel):
    session_id: str
    context_id: str
    messages: list[MessageResponse]


class DocUpload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    context_id: str | None = None


class MultiDocUpload(BaseModel):
    documents: list[DocUpload] = Field(min_length=1)


class DocUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    tags: list[str] | None = None
    context_id: str | None = None


class DocSummary(BaseModel):
    doc_id: UUID
    title: str
    tags: list[str]
    is_file: bool
    filename: str | None = None
    source_type: str
    context_id: str
    created_at: datetime


class DocListResponse(BaseModel):
    items: list[DocSummary]
    total: int
    page: int
    page_size: int


class SearchResult(BaseModel):
    doc_id: UUID
    title: str
    score: float
    chunk_index: int
    snippet: str
    context_id: str


class CountResponse(BaseModel):
    total_docs: int
    count_by_tag: dict[str, int]
    context_id: str


class HealthResponse(BaseModel):
    status: str
    default_model: str
    default_context: str
    db_status: str
    time: str
