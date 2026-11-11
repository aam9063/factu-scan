"""Albarán schemas (S2).

``hoja`` / ``codigo_tipo`` are deliberately NOT accepted on create/update:
they are server-computed via ``classify()`` (design D3).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AlbaranCreate(BaseModel):
    fecha: date
    remitente: str = Field(min_length=1)
    destinatario: str = Field(min_length=1)
    departamento_remitente: str | None = None
    departamento_destinatario: str | None = None
    mercancia: str | None = None
    bultos: int | None = Field(default=None, ge=0)
    kilos: Decimal | None = Field(default=None, ge=0)
    expedicion: str | None = None
    tipo_envio: str | None = None
    hospital: str = "Alicante"
    confianza_ocr: Literal["alta", "media", "baja"] = "alta"


class AlbaranUpdate(BaseModel):
    fecha: date | None = None
    remitente: str | None = Field(default=None, min_length=1)
    destinatario: str | None = Field(default=None, min_length=1)
    departamento_remitente: str | None = None
    departamento_destinatario: str | None = None
    mercancia: str | None = None
    bultos: int | None = Field(default=None, ge=0)
    kilos: Decimal | None = Field(default=None, ge=0)
    expedicion: str | None = None
    tipo_envio: str | None = None
    hospital: str | None = None
    confianza_ocr: Literal["alta", "media", "baja"] | None = None


class AlbaranResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fecha: date
    remitente: str
    departamento_remitente: str | None
    destinatario: str
    departamento_destinatario: str | None
    mercancia: str | None
    bultos: int | None
    kilos: Decimal | None
    expedicion: str | None
    tipo_envio: str | None
    hospital: str
    hoja: str | None
    codigo_tipo: str | None
    confianza_ocr: str | None
    created_at: datetime | None
