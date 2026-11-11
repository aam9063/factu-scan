/**
 * Classification engine for Hospital Alicante.
 * Assigns each albaran to one of the Excel sheets based on rules.
 * Rules are evaluated top-down — first match wins.
 *
 * PREVIEW-ONLY MIRROR: this module runs client-side for the live preview in
 * ReviewForm. The source of truth for stored classification is
 * backend/app/services/classification/rules.py — the server recomputes and
 * ignores any client-sent hoja/codigo_tipo.
 */

const PROVINCIAL_HOSPITALS = [
  'alicante', 'elda', 'elche', 'alcoy', 'torrevieja',
  'villajoyosa', 'denia', 'orihuela', 'marina baixa',
  'vega baja',
]

const HEALTH_CENTERS = ['c.s.', 'c. s.', 'centro de salud', 'pas ', 'sanvi', 'domus']

const NATIONAL_DESTINATIONS = [
  'puerta del hierro', 'carlos iii', 'sant pau',
  'secugen', 'cima lab', 'pamplona', 'barcelona',
  'madrid', 'fib',
]

// Rule 1 word-boundary aliases (owner-approved fix — no bare "fe" bigram).
const VALENCIA_ALIASES = ['la fe', 'hospital la fe', 'general valencia']
const VALENCIA_RE = new RegExp(`\\b(${VALENCIA_ALIASES.join('|')})\\b`, 'i')

// Provisional — owner to confirm the real accounting code (design D7).
const CS_CODIGO = '3.3'

function containsAny(text, keywords) {
  if (!text) return false
  const lower = text.toLowerCase()
  return keywords.some((kw) => lower.includes(kw))
}

function isProvincialHospital(text) {
  return containsAny(text, PROVINCIAL_HOSPITALS)
}

function isValencia(text) {
  return VALENCIA_RE.test(text || '')
}

/**
 * Column definitions per sheet.
 * VALENCIA and Almacen include "Tipo de envio"; the rest have 4 columns.
 */
export const SHEET_COLUMNS = {
  VALENCIA: ['Fecha', 'Remitente', 'Destinatario', 'Mercancía', 'Tipo de envío'],
  'Almacén': ['Fecha', 'Remitente', 'Destinatario', 'Mercancía', 'Tipo de envío'],
  'Paquetería': ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
  'CTA-SAN JUAN ORDINARIOS': ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
  NACIONAL: ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
  Provincial: ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
  'C.S.PUBLICA': ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
  'C.S.': ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
  Farmacia: ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
}

/**
 * Rules array — evaluated top-down, first match wins.
 */
const RULES = [
  // 1. VALENCIA — destinatario contains "la fe" / "general valencia" (word-boundary)
  {
    test: (a) => isValencia(a.destinatario),
    hoja: 'VALENCIA',
    codigo: '3.7',
  },

  // 2. Paqueteria — remitente "Farmacia" AND mercancia "Paqueteria"
  {
    test: (a) =>
      containsAny(a.remitente, ['farmacia']) &&
      containsAny(a.mercancia, ['paquetería', 'paqueteria']),
    hoja: 'Paquetería',
    codigo: '3.3',
  },

  // 3. CTA-SAN JUAN ORDINARIOS
  {
    test: (a) =>
      containsAny(a.remitente, ['cta', 'san juan']) ||
      containsAny(a.destinatario, ['cta', 'san juan']),
    hoja: 'CTA-SAN JUAN ORDINARIOS',
    codigo: '3.6',
  },

  // 4. NACIONAL
  {
    test: (a) => containsAny(a.destinatario, NATIONAL_DESTINATIONS),
    hoja: 'NACIONAL',
    codigo: '3.3',
  },

  // 5. Provincial — mercancia "Muestra"/"Prestamo" AND both provincial
  {
    test: (a) =>
      containsAny(a.mercancia, ['muestra', 'préstamo', 'prestamo']) &&
      isProvincialHospital(a.remitente) &&
      isProvincialHospital(a.destinatario),
    hoja: 'Provincial',
    codigo: '3.3',
  },

  // 6. C.S.PUBLICA
  {
    test: (a) =>
      containsAny(a.remitente, ['c.s.p', 'c. s. p', 'salud pública', 'salud publica']) &&
      containsAny(a.mercancia, ['vacunas']),
    hoja: 'C.S.PUBLICA',
    codigo: '3.3',
  },

  // 7. Almacen
  {
    test: (a) =>
      containsAny(a.departamento_remitente, ['almacén', 'almacen']) ||
      containsAny(a.remitente, ['almacén', 'almacen']),
    hoja: 'Almacén',
    codigo: '3.2',
  },

  // 8. Farmacia
  {
    test: (a) =>
      containsAny(a.departamento_remitente, ['farmacia']) ||
      containsAny(a.remitente, ['farmacia']),
    hoja: 'Farmacia',
    codigo: '3.2',
  },

  // 9. C.S. (health centers) — LAST so it never shadows rule 6 ("c.s." is a
  // prefix of "c.s.p").
  {
    test: (a) => containsAny(a.remitente, HEALTH_CENTERS),
    hoja: 'C.S.',
    codigo: CS_CODIGO,
  },
]

/**
 * Classify an albaran into { hoja, codigo }.
 * Returns { hoja: 'sin clasificar', codigo: null } if no rule matches.
 */
export function classify(albaran) {
  for (const rule of RULES) {
    if (rule.test(albaran)) {
      return { hoja: rule.hoja, codigo: rule.codigo }
    }
  }
  return { hoja: 'sin clasificar', codigo: null }
}

export default classify
