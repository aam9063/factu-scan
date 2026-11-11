/**
 * Albarán CRUD operations against the FastAPI backend.
 * Keeps the same return shapes as the old Supabase service ({ data, error }).
 */

import { apiFetch } from './apiClient.js'

/**
 * Save a new albaran to the database.
 */
export async function saveAlbaran(data) {
  try {
    const created = await apiFetch('/albaranes', {
      method: 'POST',
      body: JSON.stringify(data),
    })
    return { data: created, error: null }
  } catch (err) {
    console.error('Error saving albaran:', err)
    return { data: null, error: err.message }
  }
}

/**
 * Get albaranes with optional filters.
 *
 * @param {{ hospital?: string, hoja?: string, mes?: number, año?: number }} filters
 */
export async function getAlbaranes(filters = {}) {
  const params = new URLSearchParams()
  if (filters.hospital) params.append('hospital', filters.hospital)
  if (filters.hoja) params.append('hoja', filters.hoja)
  // Backend expects ASCII `anio`; the date filter only applies when both present.
  if (filters.mes && filters.año) {
    params.append('mes', filters.mes)
    params.append('anio', filters.año)
  }
  const qs = params.toString()

  try {
    const data = await apiFetch(`/albaranes${qs ? `?${qs}` : ''}`)
    return { data: data || [], error: null }
  } catch (err) {
    console.error('Error fetching albaranes:', err)
    return { data: [], error: err.message }
  }
}

/**
 * Update an existing albaran by ID.
 */
export async function updateAlbaran(id, data) {
  try {
    const updated = await apiFetch(`/albaranes/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
    return { data: updated, error: null }
  } catch (err) {
    console.error('Error updating albaran:', err)
    return { data: null, error: err.message }
  }
}

/**
 * Delete an albaran by ID.
 */
export async function deleteAlbaran(id) {
  try {
    await apiFetch(`/albaranes/${id}`, { method: 'DELETE' })
    return { error: null }
  } catch (err) {
    console.error('Error deleting albaran:', err)
    return { error: err.message }
  }
}

/**
 * Get albaranes for a specific hospital, year, and month.
 */
export async function getAlbaranesByMonth(hospital, year, month) {
  return getAlbaranes({ hospital, año: year, mes: month })
}
