"""Scan schemas (S3)."""

from typing import Literal

from pydantic import BaseModel


class ScanRequest(BaseModel):
    image: str | None = None


class ScanExtraction(BaseModel):
    fecha: str | None = None
    remitente: str | None = None
    departamento_remitente: str | None = None
    destinatario: str | None = None
    departamento_destinatario: str | None = None
    mercancia: str | None = None
    bultos: int | None = None
    tipo_envio: str | None = None
    expedicion: str | None = None


class ScanResponse(BaseModel):
    data: ScanExtraction
    confianza: Literal["alta", "media", "baja"]
