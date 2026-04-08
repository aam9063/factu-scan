/**
 * Scanner service.
 * Sends a base64-encoded image to the Supabase Edge Function for OCR extraction.
 */

import { supabase } from './supabase.js'

/**
 * Send a base64 image to the scan-albaran Edge Function and return extracted fields.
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

    const { data, error } = await supabase.functions.invoke('scan-albaran', {
      body: { image: cleanBase64 },
    })

    if (error) {
      console.error('Edge Function error:', error)
      return {
        success: false,
        error: error.message || 'Error al procesar la imagen',
      }
    }

    if (!data || !data.success) {
      return {
        success: false,
        error: data?.error || 'Respuesta inesperada del servidor',
      }
    }

    return {
      success: true,
      data: data.data,
      confianza: data.confianza || 'alta',
    }
  } catch (err) {
    console.error('Scanner service error:', err)
    return {
      success: false,
      error: 'Error de conexión. Verifica tu conexión a internet.',
    }
  }
}

export default scanAlbaran
