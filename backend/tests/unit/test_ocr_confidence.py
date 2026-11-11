"""Unit tests for confianza derivation (S3)."""

from app.services.ocr.parser import derive_confianza


def test_all_four_fields_alta():
    data = {
        "fecha": "2026-03-15",
        "remitente": "A",
        "destinatario": "B",
        "mercancia": "C",
    }
    assert derive_confianza(data) == "alta"


def test_three_fields_media():
    data = {
        "fecha": "2026-03-15",
        "remitente": "A",
        "destinatario": None,
        "mercancia": "C",
    }
    assert derive_confianza(data) == "media"


def test_two_or_fewer_fields_baja():
    assert derive_confianza({"fecha": "x", "remitente": "y"}) == "baja"
    assert derive_confianza({}) == "baja"


def test_expedicion_not_counted():
    data = {
        "fecha": None,
        "remitente": None,
        "destinatario": None,
        "mercancia": None,
        "expedicion": "EXP-1",
    }
    assert derive_confianza(data) == "baja"
