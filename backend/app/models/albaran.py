"""SQLAlchemy model mapping the EXISTING `albaranes` table.

The live Supabase table is never altered by this migration: this model reflects
the confirmed 16-column schema (owner-supplied information_schema dump) so the
new backend can read/write it directly as a Postgres role.

Confirmed (not inferred) column notes:
- `kilos` is unconstrained NUMERIC (no precision/scale).
- `hospital` DB default is 'H. Alicante' (unused in practice — the frontend
  always sends 'Alicante').
- `expedicion` is an undocumented live column (hospital/service identifier),
  now captured and exposed but NOT used by classification.
- No `updated_at` column exists.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, Numeric, Text, func, text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Albaran(Base):
    __tablename__ = "albaranes"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    fecha: Mapped[date] = mapped_column(Date)
    remitente: Mapped[str] = mapped_column(Text)
    departamento_remitente: Mapped[str | None] = mapped_column(Text)
    destinatario: Mapped[str] = mapped_column(Text)
    departamento_destinatario: Mapped[str | None] = mapped_column(Text)
    mercancia: Mapped[str | None] = mapped_column(Text)
    bultos: Mapped[int | None] = mapped_column(Integer)
    kilos: Mapped[Decimal | None] = mapped_column(Numeric)
    expedicion: Mapped[str | None] = mapped_column(Text)
    tipo_envio: Mapped[str | None] = mapped_column(Text)
    hospital: Mapped[str] = mapped_column(
        Text, server_default=text("'H. Alicante'::text")
    )
    hoja: Mapped[str | None] = mapped_column(Text)
    codigo_tipo: Mapped[str | None] = mapped_column(Text)
    confianza_ocr: Mapped[str | None] = mapped_column(
        Text, server_default=text("'alta'::text")
    )
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
