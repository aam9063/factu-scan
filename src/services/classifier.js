/**
 * Classification engine for Hospital Alicante.
 * Assigns each albaran to one of 8 Excel sheets based on rules.
 * Rules are evaluated top-down — first match wins.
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

function containsAny(text, keywords) {
  if (!text) return false
  const lower = text.toLowerCase()
  return keywords.some((kw) => lower.includes(kw))
}

function isProvincialHospital(text) {
  return containsAny(text, PROVINCIAL_HOSPITALS)
}

function isHealthCenter(text) {
  return containsAny(text, HEALTH_CENTERS)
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
  Farmacia: ['Fecha', 'Remitente', 'Destinatario', 'Mercancía'],
}

/**
 * Rules array — evaluated top-down, first match wins.
 * Each rule has a `test` function and the resulting { hoja, codigo }.
 */
const RULES = [
  // 1. VALENCIA — destinatario contains "Fe" or "General Valencia"
  {
    test: (a) => {
      const dest = (a.destinatario || '').toLowerCase()
      return dest.includes('fe') || dest.includes('general valencia')
    },
    hoja: 'VALENCIA',
    codigo: '3.7',
  },

  // 2. Paqueteria — remitente contains "Farmacia" AND mercancia contains "Paqueteria"
  {
    test: (a) =>
      containsAny(a.remitente, ['farmacia']) &&
      containsAny(a.mercancia, ['paquetería', 'paqueteria']),
    hoja: 'Paquetería',
    codigo: '3.3',
  },

  // 3. CTA-SAN JUAN ORDINARIOS — remitente or destinatario contains "CTA" or "San Juan"
  {
    test: (a) =>
      containsAny(a.remitente, ['cta', 'san juan']) ||
      containsAny(a.destinatario, ['cta', 'san juan']),
    hoja: 'CTA-SAN JUAN ORDINARIOS',
    codigo: '3.6',
  },

  // 4. NACIONAL — destinatario is outside Alicante province
  {
    test: (a) => containsAny(a.destinatario, NATIONAL_DESTINATIONS),
    hoja: 'NACIONAL',
    codigo: '3.3',
  },

  // 5. Provincial — mercancia contains "Muestra" or "Prestamo" AND both are provincial
  {
    test: (a) =>
      containsAny(a.mercancia, ['muestra', 'préstamo', 'prestamo']) &&
      isProvincialHospital(a.remitente) &&
      isProvincialHospital(a.destinatario),
    hoja: 'Provincial',
    codigo: '3.3',
  },

  // 6. C.S.PUBLICA — remitente contains "C.S.P" / "salud pública" AND mercancia contains "Vacunas"
  {
    test: (a) =>
      containsAny(a.remitente, ['c.s.p', 'c. s. p', 'salud pública', 'salud publica']) &&
      containsAny(a.mercancia, ['vacunas']),
    hoja: 'C.S.PUBLICA',
    codigo: '3.3',
  },

  // 7. Almacen — departamento_remitente or remitente contains "Almacen"
  {
    test: (a) =>
      containsAny(a.departamento_remitente, ['almacén', 'almacen']) ||
      containsAny(a.remitente, ['almacén', 'almacen']),
    hoja: 'Almacén',
    codigo: '3.2',
  },

  // 8. Farmacia — departamento_remitente or remitente contains "Farmacia"
  {
    test: (a) =>
      containsAny(a.departamento_remitente, ['farmacia']) ||
      containsAny(a.remitente, ['farmacia']),
    hoja: 'Farmacia',
    codigo: '3.2',
  },
]

/**
 * Classify an albaran into { hoja, codigo }.
 * Returns { hoja: 'sin clasificar', codigo: null } if no rule matches.
 *
 * @param {{ remitente: string, destinatario: string, mercancia?: string, tipo_envio?: string }} albaran
 * @returns {{ hoja: string, codigo: string | null }}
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
