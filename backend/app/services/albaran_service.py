"""Albarán service — orchestrates classification + persistence (S2, S4).

Server-authoritative classification (design D3): ``hoja`` / ``codigo_tipo`` are
always recomputed from the persisted field values, never trusted from the
client.
"""

from sqlalchemy.orm import Session

from app.models.albaran import Albaran
from app.repositories.albaran_repository import AlbaranRepository
from app.schemas.albaran import AlbaranCreate, AlbaranUpdate
from app.services.classification.rules import AlbaranFields, classify


class AlbaranService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = AlbaranRepository(db)

    def list(
        self,
        hospital: str | None = None,
        hoja: str | None = None,
        mes: int | None = None,
        anio: int | None = None,
    ) -> list[Albaran]:
        return self.repo.list(hospital=hospital, hoja=hoja, mes=mes, anio=anio)

    def get(self, albaran_id) -> Albaran | None:
        return self.repo.get(albaran_id)

    def create(self, payload: AlbaranCreate) -> Albaran:
        albaran = Albaran(**payload.model_dump())
        self._classify(albaran)
        self.repo.create(albaran)
        self.db.commit()
        self.db.refresh(albaran)
        return albaran

    def update(self, albaran: Albaran, payload: AlbaranUpdate) -> Albaran:
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(albaran, key, value)
        self._classify(albaran)
        self.db.commit()
        self.db.refresh(albaran)
        return albaran

    def delete(self, albaran: Albaran) -> None:
        self.repo.delete(albaran)
        self.db.commit()

    @staticmethod
    def _classify(albaran: Albaran) -> None:
        fields = AlbaranFields(
            remitente=albaran.remitente,
            departamento_remitente=albaran.departamento_remitente,
            destinatario=albaran.destinatario,
            departamento_destinatario=albaran.departamento_destinatario,
            mercancia=albaran.mercancia,
        )
        result = classify(fields)
        albaran.hoja = result.hoja
        albaran.codigo_tipo = result.codigo
