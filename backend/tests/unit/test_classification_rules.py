"""Unit tests for classification rules (S4) — highest business risk."""

import pytest

from app.services.classification.rules import AlbaranFields, Classification, classify


def _c(**fields) -> Classification:
    return classify(AlbaranFields(**fields))


def _assert(classification: Classification, hoja: str, codigo: str | None):
    assert classification.hoja == hoja
    assert classification.codigo == codigo


def test_rule1_la_fe():
    _assert(_c(destinatario="Hospital Universitari i Politècnic La Fe"), "VALENCIA", "3.7")


def test_rule1_general_valencia_alias():
    _assert(_c(destinatario="General Valencia"), "VALENCIA", "3.7")


@pytest.mark.parametrize(
    "destinatario",
    [
        "Dr. Fernández, Jefe de Servicio de Enfermería",
        "Ala Fernández",
        "Hospital General de Alicante",
    ],
)
def test_rule1_no_false_match_on_fe_bigram(destinatario):
    assert _c(destinatario=destinatario).hoja != "VALENCIA"


def test_rule2_paqueteria_requires_both():
    _assert(
        _c(remitente="Farmacia Central", mercancia="Paquetería urgente"),
        "Paquetería",
        "3.3",
    )


def test_rule3_cta_san_juan():
    _assert(_c(remitente="CTA Alicante"), "CTA-SAN JUAN ORDINARIOS", "3.6")


def test_rule4_nacional():
    _assert(_c(destinatario="Hospital Puerta del Hierro"), "NACIONAL", "3.3")


def test_rule5_provincial():
    _assert(
        _c(
            mercancia="Muestra de laboratorio",
            remitente="Hospital Elche",
            destinatario="Hospital Elda",
        ),
        "Provincial",
        "3.3",
    )


def test_rule6_cs_publica_vacunas():
    _assert(
        _c(remitente="C.S.P. Salud Pública", mercancia="Vacunas COVID"),
        "C.S.PUBLICA",
        "3.3",
    )


def test_rule7_almacen():
    _assert(_c(departamento_remitente="Almacén General"), "Almacén", "3.2")


def test_rule8_farmacia():
    _assert(_c(remitente="Farmacia Hospitalaria"), "Farmacia", "3.2")


def test_rule9_cs_health_center():
    _assert(_c(remitente="C.S. Babel"), "C.S.", "3.3")


def test_rule9_does_not_shadow_rule6():
    # "c.s." is a prefix of "c.s.p" — rule 6 must win.
    _assert(
        _c(remitente="C.S.P. Salud Pública", mercancia="Vacunas"),
        "C.S.PUBLICA",
        "3.3",
    )


def test_no_rule_matches():
    _assert(_c(remitente="X", destinatario="Y"), "sin clasificar", None)
