import axios from 'axios'

const CONFIGURED_API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
const IS_REMOTE_BROWSER =
  typeof window !== 'undefined' &&
  Boolean(window.location?.hostname) &&
  window.location.hostname !== 'localhost' &&
  window.location.hostname !== '127.0.0.1'

export const API_BASE_URL =
  import.meta.env.DEV && IS_REMOTE_BROWSER && CONFIGURED_API_BASE_URL.includes('localhost:8000')
    ? '/api/v1'
    : CONFIGURED_API_BASE_URL

const ACCESS_KEY = 'agrisathi_access'
const REFRESH_KEY = 'agrisathi_refresh'

export const tokenStore = {
  get access() {
    return localStorage.getItem(ACCESS_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY)
  },
  set({ access, refresh }) {
    if (access) localStorage.setItem(ACCESS_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
})

/**
 * Django's own admin site is not under /api/v1, and the React dev server does not
 * proxy it, so relative links would hit Vite and 404. Build the URL on the API origin
 * and accept either an admin-relative path or a full /django/admin/... path.
 */
export function djangoAdminUrl(path = '') {
  const relative = String(path || '')
    .replace(/^\/+/, '')
    .replace(/^django\/admin\/?/, '')
  let origin = ''
  try {
    origin = new URL(API_BASE_URL).origin
  } catch {
    origin = window.location.origin
  }
  return `${origin}/django/admin/${relative}`
}

/** Resolve `/media/...` paths against the API origin when frontend & backend are on different hosts. */
export function resolveMediaUrl(url) {
  if (!url) return url
  if (/^https?:\/\//i.test(url)) return url
  try {
    return `${new URL(API_BASE_URL).origin}${url.startsWith('/') ? '' : '/'}${url}`
  } catch {
    return url
  }
}

api.interceptors.request.use((config) => {
  const token = tokenStore.access
  if (token) config.headers.Authorization = `Bearer ${token}`
  // FormData must not inherit the JSON content type: axios' default transform would
  // serialise it to `{}` and silently drop every uploaded file.
  if (config.data instanceof FormData) {
    delete config.headers['Content-Type']
    delete config.headers['content-type']
  }
  return config
})

let refreshInFlight = null

async function refreshAccessToken() {
  if (!tokenStore.refresh) throw new Error('no refresh token')
  const { data } = await axios.post(`${API_BASE_URL}/auth/token/refresh/`, {
    refresh: tokenStore.refresh,
  })
  tokenStore.set({ access: data.access })
  return data.access
}

/** Attach a readable message to every failed request so pages can render honest errors. */
export function normalizeError(error) {
  if (!error.response) {
    const message =
      error.code === 'ECONNABORTED'
        ? 'The request timed out. Please try again.'
        : 'Cannot reach the AgriSathi server. Check that the backend is running on port 8000.'
    return { message, status: 0, kind: 'network', errors: {} }
  }
  const { status, data } = error.response
  const payload = data?.error
  let message =
    payload?.message ||
    (typeof data?.detail === 'string' ? data.detail : null) ||
    (status === 404
      ? 'Not found.'
      : status === 403
        ? 'You do not have permission to do this.'
        : status === 400
          ? 'Please correct the highlighted fields.'
          : status >= 500
            ? 'The server could not complete this request.'
            : 'Request failed.')
  const errors = payload?.errors || (typeof data === 'object' && data && !data.success ? data : {})
  return { message, status, kind: status === 503 ? 'unavailable' : 'http', errors }
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    const status = error.response?.status
    if (status === 401 && original && !original._retry && tokenStore.refresh) {
      original._retry = true
      try {
        refreshInFlight = refreshInFlight || refreshAccessToken()
        const access = await refreshInFlight
        refreshInFlight = null
        original.headers.Authorization = `Bearer ${access}`
        return api(original)
      } catch {
        refreshInFlight = null
        tokenStore.clear()
        window.dispatchEvent(new Event('agrisathi:signed-out'))
      }
    }
    error.friendly = normalizeError(error)
    return Promise.reject(error)
  },
)

/** Unwrap DRF paginated and plain list payloads into a shape pages can rely on. */
export function unwrapList(data) {
  if (Array.isArray(data)) return { results: data, count: data.length, next: null, previous: null }
  return {
    results: data?.results ?? [],
    count: data?.count ?? (data?.results?.length || 0),
    next: data?.next ?? null,
    previous: data?.previous ?? null,
  }
}

export function toFormData(obj) {
  const form = new FormData()
  Object.entries(obj || {}).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return
    form.append(key, value)
  })
  return form
}

export function buildQuery(params) {
  const cleaned = Object.fromEntries(
    Object.entries(params || {}).filter(([, v]) => v !== undefined && v !== null && v !== ''),
  )
  return new URLSearchParams(cleaned).toString()
}
