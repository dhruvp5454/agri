import { API_BASE_URL, api, buildQuery } from './api'
import { createResource } from './resource'

/**
 * Crop traceability (wave 3, app `traceability`).
 *
 * The orchestrator re-exports this module from services/index.js; the pages import it directly
 * from here so this app never depends on a shared file it does not own.
 *
 * Two kinds of call live in this file, and the difference is the whole product:
 *
 * * the farmer's own surface (`traceBatches`, `trace.publish`, `trace.qrBlob`, …) goes through
 *   the kit's `api` instance, so the Bearer token travels and Django decides everything;
 * * the public surface (`trace.lookup`, `trace.verify`) is fetched with plain `fetch` and **no
 *   credentials at all**. A verification page must open for a buyer, a stranger and somebody who
 *   happens to hold an expired token, so sending a token there is a bug, not a feature. Those
 *   errors get the same `{ message, status, kind, errors }` shape the kit's `normalizeError`
 *   produces, so pages render them through `ErrorState` like any other failure.
 */

/** The farmer's own lots: list / retrieve / create / patch / delete. */
export const traceBatches = createResource('traceability/batches')

/**
 * The two rows a batch may point at. Read-only helpers defined here rather than pulled from the
 * services barrel, so the trace pages stay independent of files other apps are editing.
 * `marketplace` has no "mine" filter, so the page keeps rows whose `seller_id` is the caller.
 */
export const traceFarms = createResource('farms')
export const traceListings = createResource('marketplace/listings')

/** Same envelope `normalizeError` builds, so `err.friendly` works on a public fetch too. */
function publicError(message, status, errors = {}) {
  const error = new Error(message)
  error.friendly = { message, status, kind: status === 0 ? 'network' : 'http', errors }
  return error
}

async function publicRequest(path) {
  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      credentials: 'omit',
    })
  } catch {
    throw publicError(
      'Cannot reach the AgriSathi server. Check your connection and try again.',
      0,
    )
  }
  const text = await response.text()
  let payload = null
  try {
    payload = text ? JSON.parse(text) : null
  } catch {
    payload = null
  }
  if (!response.ok) {
    throw publicError(
      payload?.error?.message ||
        (response.status === 404
          ? 'No published AgriSathi trace matches that code.'
          : 'The server could not complete this request.'),
      response.status,
      payload?.error?.errors || {},
    )
  }
  if (!payload) throw publicError('The server returned an unreadable answer.', response.status)
  return payload
}

export const trace = {
  // ---- dashboard strip + the publish machine ----
  summary: () => api.get('/traceability/summary/').then((r) => r.data),
  publish: (id) => api.post(`/traceability/batches/${id}/publish/`, {}).then((r) => r.data),
  withdraw: (id) => api.post(`/traceability/batches/${id}/withdraw/`, {}).then((r) => r.data),

  // ---- the journey: a plain array oldest first, both on the detail surface and inline ----
  events: (id) => api.get(`/traceability/batches/${id}/events/`).then((r) => r.data),
  addEvent: (id, payload) =>
    api.post(`/traceability/batches/${id}/events/`, payload).then((r) => r.data),

  /**
   * The passport's one write, and it is not available to the lot's owner: recording that a
   * stage was compared with the lot's own records is an administrator's decision. `DELETE`
   * takes the stamp back off. Neither verb edits the stage's words.
   */
  checkStage: (id, eventId, note = '') =>
    api.post(`/traceability/batches/${id}/events/${eventId}/check/`, { note }).then((r) => r.data),
  uncheckStage: (id, eventId) =>
    api.delete(`/traceability/batches/${id}/events/${eventId}/check/`).then((r) => r.data),

  /**
   * The QR picture, fetched as a blob: `<img src>` cannot attach an Authorization header, and
   * this endpoint is deliberately not public — a QR of a draft lot is a dead handle.
   */
  async qrBlob(id, format = 'svg') {
    const { data } = await api.get(
      `/traceability/batches/${id}/qr/?${buildQuery({ format })}`,
      { responseType: 'blob' },
    )
    return data
  },

  // ---- public, credential-free ----
  lookup: (code) => publicRequest(`/traceability/lookup/?${buildQuery({ code })}`),
  verify: (code) => publicRequest(`/traceability/public/${encodeURIComponent(String(code || '').trim())}/`),
}

/** `agrisathi-AGT-XXXXXXXXXX.svg` — the filename the server suggests in Content-Disposition. */
export function qrFileName(publicCode, format = 'svg') {
  return `agrisathi-${publicCode || 'trace'}.${format}`
}

export default trace
