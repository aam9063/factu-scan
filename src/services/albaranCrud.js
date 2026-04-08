/**
 * Albaran CRUD operations against Supabase.
 */

import { supabase } from './supabase.js'

/**
 * Save a new albaran to the database.
 *
 * @param {object} data - Albaran fields (fecha, remitente, destinatario, mercancia, etc.)
 * @returns {Promise<{ data: object|null, error: string|null }>}
 */
export async function saveAlbaran(data) {
  const { data: inserted, error } = await supabase
    .from('albaranes')
    .insert(data)
    .select()
    .single()

  if (error) {
    console.error('Error saving albaran:', error)
    return { data: null, error: error.message }
  }

  return { data: inserted, error: null }
}

/**
 * Get albaranes with optional filters.
 *
 * @param {{ hospital?: string, hoja?: string, mes?: number, año?: number }} filters
 * @returns {Promise<{ data: Array, error: string|null }>}
 */
export async function getAlbaranes(filters = {}) {
  let query = supabase
    .from('albaranes')
    .select('*')
    .order('fecha', { ascending: false })

  if (filters.hospital) {
    query = query.eq('hospital', filters.hospital)
  }

  if (filters.hoja) {
    query = query.eq('hoja', filters.hoja)
  }

  if (filters.mes && filters.año) {
    const startDate = `${filters.año}-${String(filters.mes).padStart(2, '0')}-01`
    const endMonth = filters.mes === 12 ? 1 : filters.mes + 1
    const endYear = filters.mes === 12 ? filters.año + 1 : filters.año
    const endDate = `${endYear}-${String(endMonth).padStart(2, '0')}-01`
    query = query.gte('fecha', startDate).lt('fecha', endDate)
  }

  const { data, error } = await query

  if (error) {
    console.error('Error fetching albaranes:', error)
    return { data: [], error: error.message }
  }

  return { data: data || [], error: null }
}

/**
 * Update an existing albaran by ID.
 *
 * @param {string} id - UUID of the albaran
 * @param {object} data - Fields to update
 * @returns {Promise<{ data: object|null, error: string|null }>}
 */
export async function updateAlbaran(id, data) {
  const { data: updated, error } = await supabase
    .from('albaranes')
    .update(data)
    .eq('id', id)
    .select()
    .single()

  if (error) {
    console.error('Error updating albaran:', error)
    return { data: null, error: error.message }
  }

  return { data: updated, error: null }
}

/**
 * Delete an albaran by ID.
 *
 * @param {string} id - UUID of the albaran
 * @returns {Promise<{ error: string|null }>}
 */
export async function deleteAlbaran(id) {
  const { error } = await supabase
    .from('albaranes')
    .delete()
    .eq('id', id)

  if (error) {
    console.error('Error deleting albaran:', error)
    return { error: error.message }
  }

  return { error: null }
}

/**
 * Get albaranes for a specific hospital, year, and month.
 * Convenience wrapper for the export view.
 *
 * @param {string} hospital
 * @param {number} year
 * @param {number} month - 1-12
 * @returns {Promise<{ data: Array, error: string|null }>}
 */
export async function getAlbaranesByMonth(hospital, year, month) {
  return getAlbaranes({ hospital, año: year, mes: month })
}
