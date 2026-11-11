"""Classification rules (S4): 9 ordered, first-match-wins.

Ported 1:1 from ``src/services/classifier.js`` with two owner-approved changes:
- Rule 1 fixed: word-boundary regex over an explicit alias list instead of the
  bare ``"fe"`` substring (which false-matched "Jefe", "Enfermería",
  "Fernández", "Ala Fernández").
- Rule 9 (``C.S.``) activated from the dormant ``HEALTH_CENTERS`` code, placed
  LAST (position 9) so it never shadows rule 6 (``"c.s."`` is a prefix of
  ``"c.s.p"``).

All string matching is case-insensitive substring matching on the lowercased
value(s), mirroring the JS ``containsAny`` semantics (no accent folding).
"""

import re
from dataclasses import dataclass
from typing import Callable

from app.services.classification import keywords

# Provisional (design D7): owner to confirm the real accounting code. Not read
# by any external system; excelExport groups by `hoja` only.
CS_CODIGO = "3.3"

_VALENCIA_ALIASES = ["la fe", "hospital la fe", "general valencia"]
_VALENCIA_RE = re.compile(
    r"\b(" + "|".join(re.escape(a) for a in _VALENCIA_ALIASES) + r")\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Classification:
    hoja: str
    codigo: str | None


@dataclass(frozen=True)
class AlbaranFields:
    remitente: str | None = None
    departamento_remitente: str | None = None
    destinatario: str | None = None
    departamento_destinatario: str | None = None
    mercancia: str | None = None


@dataclass(frozen=True)
class Rule:
    name: str
    test: Callable[[AlbaranFields], bool]
    hoja: str
    codigo: str | None


def _lower(value: str | None) -> str:
    return (value or "").lower()


def _contains_any(value: str | None, terms: list[str]) -> bool:
    text = _lower(value)
    return any(term in text for term in terms)


def _is_valencia(text: str | None) -> bool:
    return bool(_VALENCIA_RE.search(_lower(text)))


_RULES: list[Rule] = [
    Rule("Valencia", lambda a: _is_valencia(a.destinatario), "VALENCIA", "3.7"),
    Rule(
        "Paquetería",
        lambda a: _contains_any(a.remitente, ["farmacia"])
        and _contains_any(a.mercancia, ["paquetería", "paqueteria"]),
        "Paquetería",
        "3.3",
    ),
    Rule(
        "CTA/San Juan",
        lambda a: _contains_any(a.remitente, ["cta", "san juan"])
        or _contains_any(a.destinatario, ["cta", "san juan"]),
        "CTA-SAN JUAN ORDINARIOS",
        "3.6",
    ),
    Rule(
        "Nacional",
        lambda a: _contains_any(a.destinatario, keywords.NATIONAL_DESTINATIONS),
        "NACIONAL",
        "3.3",
    ),
    Rule(
        "Provincial",
        lambda a: _contains_any(a.mercancia, ["muestra", "préstamo", "prestamo"])
        and _contains_any(a.remitente, keywords.PROVINCIAL_HOSPITALS)
        and _contains_any(a.destinatario, keywords.PROVINCIAL_HOSPITALS),
        "Provincial",
        "3.3",
    ),
    Rule(
        "C.S.PUBLICA",
        lambda a: _contains_any(
            a.remitente, ["c.s.p", "c. s. p", "salud pública", "salud publica"]
        )
        and _contains_any(a.mercancia, ["vacunas"]),
        "C.S.PUBLICA",
        "3.3",
    ),
    Rule(
        "Almacén",
        lambda a: _contains_any(a.departamento_remitente, ["almacén", "almacen"])
        or _contains_any(a.remitente, ["almacén", "almacen"]),
        "Almacén",
        "3.2",
    ),
    Rule(
        "Farmacia",
        lambda a: _contains_any(a.departamento_remitente, ["farmacia"])
        or _contains_any(a.remitente, ["farmacia"]),
        "Farmacia",
        "3.2",
    ),
    Rule(
        "C.S.",
        lambda a: _contains_any(a.remitente, keywords.HEALTH_CENTERS),
        "C.S.",
        CS_CODIGO,
    ),
]

RULES: list[Rule] = list(_RULES)


def classify(a: AlbaranFields) -> Classification:
    """Return the first matching rule's ``{hoja, codigo}``, else unclassified."""
    for rule in RULES:
        if rule.test(a):
            return Classification(rule.hoja, rule.codigo)
    return Classification("sin clasificar", None)
