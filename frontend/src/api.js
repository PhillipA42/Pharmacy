const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

export async function apiRequest(path, { token, pharmacyId, anonymous = false, ...options } = {}) {
  const storedSession = anonymous ? null : readSession()
  let activeToken = anonymous ? token : storedSession?.access || token
  const send = (accessToken) => {
    const headers = new Headers(options.headers || {})
    if (options.body && !(options.body instanceof FormData)) {
      headers.set('Content-Type', 'application/json')
    }
    if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
    if (pharmacyId) headers.set('X-Pharmacy-ID', String(pharmacyId))
    return fetch(`${API_BASE}${path}`, { ...options, headers })
  }

  let response = await send(activeToken)
  if (response.status === 401 && activeToken && storedSession?.refresh) {
    const refreshResponse = await fetch(`${API_BASE}/api/auth/token/refresh/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh: storedSession.refresh }),
    })
    if (refreshResponse.ok) {
      const refreshed = await refreshResponse.json()
      activeToken = refreshed.access
      saveSession({ ...storedSession, access: activeToken, refresh: refreshed.refresh || storedSession.refresh })
      response = await send(activeToken)
    }
  }
  const payload = response.status === 204 ? null : await response.json().catch(() => null)
  if (!response.ok) {
    const detail = payload?.detail
    const fieldErrors = payload && typeof payload === 'object'
      ? Object.entries(payload).filter(([key]) => key !== 'detail').flatMap(([field, errors]) =>
        (Array.isArray(errors) ? errors : [errors]).map((error) => `${field === 'non_field_errors' ? '' : `${field}: `}${error}`),
      )
      : []
    const message = Array.isArray(detail) ? detail.join(' ') : detail || fieldErrors.join(' ') || payload?.message
    const error = new Error(message || `Request failed (${response.status}).`)
    error.status = response.status
    throw error
  }
  return payload
}

export function saveSession(session) {
  localStorage.setItem('pharmora.session', JSON.stringify(session))
}

export function readSession() {
  try {
    return JSON.parse(localStorage.getItem('pharmora.session') || 'null')
  } catch {
    localStorage.removeItem('pharmora.session')
    return null
  }
}

export function clearSession() {
  localStorage.removeItem('pharmora.session')
}
