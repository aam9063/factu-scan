"""Seed sample albaranes for local dev and integration tests (8.2)."""

from datetime import date

from app.models.albaran import Albaran


def seed_albaranes(db) -> list[Albaran]:
    """Insert a few deterministic sample albaranes across months/hojas."""
    samples = [
        Albaran(
            fecha=date(2026, 3, 10),
            remitente="Farmacia Central",
            destinatario="Hospital General",
            mercancia="Medicamentos",
            hospital="Alicante",
            hoja="Farmacia",
            codigo_tipo="3.2",
        ),
        Albaran(
            fecha=date(2026, 3, 20),
            remitente="CTA Alicante",
            destinatario="Hospital Elche",
            mercancia="Muestras",
            hospital="Alicante",
            hoja="CTA-SAN JUAN ORDINARIOS",
            codigo_tipo="3.6",
        ),
        Albaran(
            fecha=date(2026, 4, 5),
            remitente="Hospital Elche",
            destinatario="Hospital Puerta del Hierro",
            mercancia="Equipos",
            hospital="Alicante",
            hoja="NACIONAL",
            codigo_tipo="3.3",
        ),
    ]
    db.add_all(samples)
    db.flush()
    return samples
