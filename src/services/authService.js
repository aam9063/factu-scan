/**
 * Auth service — login / logout / token state against the backend.
 */

import { API_BASE, clearToken, getToken, setToken } from './apiClient.js'

export async function login(username, password) {
  const form = new URLSearchParams()
  form.append('username', username)
  form.append('password', password)

  let response
  try {
    response = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: form.toString(),
    })
  } catch {
    throw new Error('Error de conexión. Verifica tu conexión a internet.')
  }

  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(body?.error?.message || 'Credenciales inválidas')
  }

  setToken(body.access_token)
  return body
}

export function logout() {
  clearToken()
}

export function isAuthenticated() {
  return Boolean(getToken())
}
