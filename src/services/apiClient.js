/**
 * API client — thin fetch wrapper for the FastAPI backend.
 * Centralizes the base URL, adds the Bearer token, and handles 401 (logout).
 */

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'

const TOKEN_KEY = 'factuscan_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
}

export async function apiFetch(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  }
  const token = getToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  let response
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  } catch {
    throw new Error('Error de conexión. Verifica tu conexión a internet.')
  }

  if (response.status === 401) {
    clearToken()
    window.dispatchEvent(new Event('factuscan:unauthorized'))
  }

  if (response.status === 204) {
    return null
  }

  const body = await response.json().catch(() => null)

  if (!response.ok) {
    const message = body?.error?.message || `Error ${response.status}`
    throw new Error(message)
  }

  return body
}

export { API_BASE }
