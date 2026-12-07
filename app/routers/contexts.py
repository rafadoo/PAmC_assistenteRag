"""CRUD de assistentes/contextos."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.infra.db import get_db
from app.schemas import ContextCreate, ContextResponse, ContextUpdate
from app.security import verify_token
from app.services.contexts import ContextService

router = APIRouter(
    prefix="/contexts",
    tags=["Contexts"],
    dependencies=[Depends(verify_token)],
)


@router.post("", response_model=ContextResponse, status_code=201)
def create_context(
    payload: ContextCreate,
    db: Session = Depends(get_db),
) -> ContextResponse:
    return ContextResponse.model_validate(ContextService(db).create(payload))


@router.get("", response_model=list[ContextResponse])
def list_contexts(db: Session = Depends(get_db)) -> list[ContextResponse]:
    return [ContextResponse.model_validate(item) for item in ContextService(db).list()]


@router.get("/{slug}", response_model=ContextResponse)
def get_context(slug: str, db: Session = Depends(get_db)) -> ContextResponse:
    return ContextResponse.model_validate(ContextService(db).get(slug))


@router.put("/{slug}", response_model=ContextResponse)
def update_context(
    slug: str,
    payload: ContextUpdate,
    db: Session = Depends(get_db),
) -> ContextResponse:
    return ContextResponse.model_validate(ContextService(db).update(slug, payload))


@router.delete("/{slug}", status_code=204)
def delete_context(slug: str, db: Session = Depends(get_db)) -> Response:
    ContextService(db).remove(slug)
    return Response(status_code=204)
