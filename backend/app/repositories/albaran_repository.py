"""Albarán persistence — the only place that builds `albaranes` queries.

Filter semantics mirror the current ``getAlbaranes`` exactly (S2): ``hospital``
and ``hoja`` are equality filters; the ``mes``/``anio`` date range applies ONLY
when BOTH are present, as a half-open ``[start-of-month, start-of-next-month)``
range, and is silently skipped otherwise.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.albaran import Albaran


def month_bounds(mes: int, anio: int) -> tuple[date, date]:
    """Half-open ``[start, next-month)`` range for a 1-based month/year pair."""
    start = date(anio, mes, 1)
    if mes == 12:
        end = date(anio + 1, 1, 1)
    else:
        end = date(anio, mes + 1, 1)
    return start, end


class AlbaranRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(
        self,
        hospital: str | None = None,
        hoja: str | None = None,
        mes: int | None = None,
        anio: int | None = None,
    ) -> list[Albaran]:
        query = select(Albaran).order_by(Albaran.fecha.desc())

        if hospital:
            query = query.where(Albaran.hospital == hospital)
        if hoja:
            query = query.where(Albaran.hoja == hoja)
        if mes is not None and anio is not None:
            start, end = month_bounds(mes, anio)
            query = query.where(Albaran.fecha >= start, Albaran.fecha < end)

        return list(self.db.scalars(query).all())

    def get(self, albaran_id) -> Albaran | None:
        return self.db.get(Albaran, albaran_id)

    def create(self, albaran: Albaran) -> Albaran:
        self.db.add(albaran)
        self.db.flush()
        return albaran

    def delete(self, albaran: Albaran) -> None:
        self.db.delete(albaran)
        self.db.flush()
