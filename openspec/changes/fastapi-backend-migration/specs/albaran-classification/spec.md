# Delta for albaran-classification

This is the highest-risk capability in the migration: it drives real monthly
reconciliation Excel exports for a live hospital courier operation. Rules are
ported 1:1 from `src/services/classifier.js` except the two changes below,
both owner-approved (proposal Open Questions 4 and 5, RESOLVED).

## ADDED Requirements

### Requirement: Ordered, First-Match-Wins Rule Evaluation

The system MUST evaluate the 9 classification rules below in strict numeric
order and MUST return the `{ hoja, codigo }` of the FIRST rule whose
predicate matches, without evaluating subsequent rules. All string
comparisons MUST be case-insensitive substring matches on the lowercased
field value(s), matching current `containsAny` semantics. If no rule
matches, the system MUST return `{ hoja: 'sin clasificar', codigo: null }`.
Classification MUST run at write-time only and MUST NOT be backfilled onto
existing rows.

| # | Rule | Predicate | hoja | codigo |
|---|------|-----------|------|--------|
| 1 | Valencia (FIXED) | `destinatario` contains `"la fe"` OR `"general valencia"` | VALENCIA | 3.7 |
| 2 | Paquetería | `remitente` contains `"farmacia"` AND `mercancia` contains `"paquetería"`/`"paqueteria"` | Paquetería | 3.3 |
| 3 | CTA/San Juan | `remitente` OR `destinatario` contains `"cta"`/`"san juan"` | CTA-SAN JUAN ORDINARIOS | 3.6 |
| 4 | Nacional | `destinatario` matches `NATIONAL_DESTINATIONS` list | NACIONAL | 3.3 |
| 5 | Provincial | `mercancia` contains `"muestra"`/`"préstamo"`/`"prestamo"` AND both `remitente` and `destinatario` match `PROVINCIAL_HOSPITALS` list | Provincial | 3.3 |
| 6 | C.S.PUBLICA | `remitente` contains `"c.s.p"`/`"c. s. p"`/`"salud pública"`/`"salud publica"` AND `mercancia` contains `"vacunas"` | C.S.PUBLICA | 3.3 |
| 7 | Almacén | `departamento_remitente` OR `remitente` contains `"almacén"`/`"almacen"` | Almacén | 3.2 |
| 8 | Farmacia | `departamento_remitente` OR `remitente` contains `"farmacia"` | Farmacia | 3.2 |
| 9 | C.S. (NEW) | `remitente` matches `HEALTH_CENTERS`: `"c.s."`, `"c. s."`, `"centro de salud"`, `"pas "`, `"sanvi"`, `"domus"` | C.S. | **OPEN — see Open Items** |

Rule 9 MUST be evaluated last (position 9, after all other 8 rules,
including rule 6) so it never shadows rule 6's narrower vaccines-specific
match — the keyword `"c.s."` is a prefix of `"c.s.p"`, per the proposal's
risk mitigation.

#### Scenario: Rule 1 — precise La Fe match (fixed)

- GIVEN `destinatario = "Hospital Universitari i Politècnic La Fe"`
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'VALENCIA', codigo: '3.7' }`

#### Scenario: Rule 1 — no longer false-matches bare "fe" bigram

- GIVEN `destinatario = "Dr. Fernández, Jefe de Servicio de Enfermería"`
- WHEN classify() runs
- THEN the result MUST NOT be `VALENCIA` (falls through to later rules or `sin clasificar`)

#### Scenario: Rule 1 — General Valencia alias preserved

- GIVEN `destinatario = "General Valencia"`
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'VALENCIA', codigo: '3.7' }`

#### Scenario: Rule 2 — Paquetería requires both remitente and mercancia

- GIVEN `remitente = "Farmacia Central"` AND `mercancia = "Paquetería urgente"`
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'Paquetería', codigo: '3.3' }`

#### Scenario: Rule 3 — CTA/San Juan matches either party

- GIVEN `remitente = "CTA Alicante"` (destinatario irrelevant)
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'CTA-SAN JUAN ORDINARIOS', codigo: '3.6' }`

#### Scenario: Rule 4 — Nacional destination list

- GIVEN `destinatario = "Hospital Puerta del Hierro"`
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'NACIONAL', codigo: '3.3' }`

#### Scenario: Rule 5 — Provincial requires both parties provincial and sample/loan cargo

- GIVEN `mercancia = "Muestra de laboratorio"`, `remitente = "Hospital Elche"`, `destinatario = "Hospital Elda"`
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'Provincial', codigo: '3.3' }`

#### Scenario: Rule 6 — C.S.PUBLICA vacunas

- GIVEN `remitente = "C.S.P. Salud Pública"`, `mercancia = "Vacunas COVID"`
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'C.S.PUBLICA', codigo: '3.3' }`

#### Scenario: Rule 7 — Almacén by department or remitente

- GIVEN `departamento_remitente = "Almacén General"`
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'Almacén', codigo: '3.2' }`

#### Scenario: Rule 8 — Farmacia fallback

- GIVEN `remitente = "Farmacia Hospitalaria"` and no earlier rule matches
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'Farmacia', codigo: '3.2' }`

#### Scenario: Rule 9 — new C.S. rule matches health-center remitente

- GIVEN `remitente = "C.S. Babel"` and no rules 1-8 match (in particular NOT `"c.s.p"`/`"salud pública"` combined with `"vacunas"`, which would trigger rule 6 first)
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'C.S.', codigo: <see Open Items> }`

#### Scenario: Rule 9 does not shadow rule 6

- GIVEN `remitente = "C.S.P. Salud Pública"`, `mercancia = "Vacunas"` (matches both rule 6 and rule 9's keyword `"c.s."` as a prefix of `"c.s.p"`)
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'C.S.PUBLICA', codigo: '3.3' }` (rule 6 wins because it is evaluated first)

#### Scenario: No rule matches

- GIVEN an albarán whose fields match none of the 9 predicates
- WHEN classify() runs
- THEN the result MUST be `{ hoja: 'sin clasificar', codigo: null }`

### Requirement: Sheet Column Layout Including New C.S. Sheet

The system MUST expose a `SHEET_COLUMNS` mapping from `hoja` to its Excel
export column list, ported 1:1 from `classifier.js` plus a new `C.S.` entry.
`VALENCIA` and `Almacén` MUST have 5 columns (including `"Tipo de envío"`).
All other sheets, including the new `C.S.`, MUST have exactly 4 columns:
`Fecha, Remitente, Destinatario, Mercancía`.

#### Scenario: C.S. sheet has 4 columns, no Tipo de envío

- WHEN `SHEET_COLUMNS['C.S.']` is queried
- THEN it MUST return exactly `['Fecha', 'Remitente', 'Destinatario', 'Mercancía']`

#### Scenario: VALENCIA and Almacén retain 5 columns

- WHEN `SHEET_COLUMNS['VALENCIA']` or `SHEET_COLUMNS['Almacén']` is queried
- THEN it MUST include `"Tipo de envío"` as a 5th column

## Open Items

- **`codigo` value for rule 9 (C.S.) is unspecified.** No source in
  `classifier.js`, `exploration.md`, or the proposal defines a `codigo_tipo`
  for the new `C.S.` sheet — every existing rule has one (e.g. `3.2`, `3.3`),
  but the 9th rule was dormant code with no accounting code ever assigned.
  This MUST be resolved with the business owner before `sdd-design` freezes
  the rule implementation; do not guess a numeric code for a production
  reconciliation export.
- **Rule 1's exact matching phrase (`"la fe"`) is not yet verified against
  real production `destinatario` strings.** The proposal names this as the
  intended fix; confirm it does not introduce new false negatives (e.g. a
  destinatario spelled without the "la" article) against a sample of real
  historical data before/during implementation.
