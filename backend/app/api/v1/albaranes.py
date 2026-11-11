"""Albarán CRUD endpoints (S2)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.errors import NotFoundError
from app.models.user import User
from app.schemas.albaran import AlbaranCreate, AlbaranResponse, AlbaranUpdate
from app.services.albaran_service import AlbaranService

router = APIRouter(prefix="/albaranes", tags=["albaranes"])


@router.get("", response_model=list[AlbaranResponse])
def list_albaranes(
    hospital: str | None = None,
    hoja: str | None = None,
    mes: int | None = Query(default=None, ge=1, le=12),
    anio: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list:
    return AlbaranService(db).list(hospital=hospital, hoja=hoja, mes=mes, anio=anio)


@router.post("", response_model=AlbaranResponse, status_code=201)
def create_albaran(
    payload: AlbaranCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> AlbaranResponse:
    return AlbaranService(db).create(payload)


@router.get("/{albaran_id}", response_model=AlbaranResponse)
def get_albaran(
    albaran_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> AlbaranResponse:
    albaran = AlbaranService(db).get(albaran_id)
    if albaran is None:
        raise NotFoundError("Albarán not found")
    return albaran


@router.patch("/{albaran_id}", response_model=AlbaranResponse)
def update_albaran(
    albaran_id: uuid.UUID,
    payload: AlbaranUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> AlbaranResponse:
    service = AlbaranService(db)
    albaran = service.get(albaran_id)
    if albaran is None:
        raise NotFoundError("Albarán not found")
    return service.update(albaran, payload)


@router.delete("/{albaran_id}", status_code=204)
def delete_albaran(
    albaran_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> None:
    service = AlbaranService(db)
    albaran = service.get(albaran_id)
    if albaran is None:
        raise NotFoundError("Albarán not found")
    service.delete(albaran)
    return None
