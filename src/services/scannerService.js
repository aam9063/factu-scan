/**
 * Scanner service.
 * Sends a base64-encoded image to the FastAPI /scan endpoint for OCR extraction.
 */

import { apiFetch } from './apiClient.js'

/**
 * Send a base64 image to the scan endpoint and return extracted fields.
 *
 * @param {string} base64Image - The image encoded as a base64 string (without data URI prefix)
 * @returns {Promise<{ success: boolean, data?: object, confianza?: string, error?: string }>}
 */
export async function scanAlbaran(base64Image) {
  try {
    if (!base64Image) {
      return { success: false, error: 'No se proporcionó imagen' }
    }

    // Strip data URI prefix if present (e.g. "data:image/jpeg;base64,")
    const cleanBase64 = base64Image.includes(',')
      ? base64Image.split(',')[1]
      : base64Image

    const result = await apiFetch('/scan', {
      method: 'POST',
      body: JSON.stringify({ image: cleanBase64 }),
    })

    return {
      success: true,
      data: result.data,
      confianza: result.confianza || 'alta',
    }
  } catch (err) {
    console.error('Scanner service error:', err)
    return {
      success: false,
      error: err.message || 'Error de conexión. Verifica tu conexión a internet.',
    }
  }
}

export default scanAlbaran
