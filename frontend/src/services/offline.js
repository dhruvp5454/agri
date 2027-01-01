/**
 * Offline farming queue.
 *
 * The honest claim this file backs: notes, tasks and records you type keep working without
 * a signal and are applied when connectivity returns. It is a browser-side queue of *real*
 * API calls - not a service worker, and it does not make the whole app work offline. While
 * there is no network the intended call is parked in localStorage; "Sync now" replays each
 * parked call through the same endpoints the online pages use, then tells the AgriSathi
 * ledger how each replay went so a second device sees the truth and nothing double-applies.
 *
 * Degrades safely: if `crypto.randomUUID` is unavailable (older or non-secure context) a
 * hand-made id is used; if localStorage is unavailable (private mode) an in-memory store
 * keeps the queue alive for the session so nothing throws.
 */

export const STORAGE_KEY = 'agrisathi.offline.v1'
export const MAX_4X_RETRY = 2 // a mutation that returns 4xx twice stops being replayed

// ------------------------------------------------------------------ storage

let memoryFallback = null
let storageWorks = true

function rawStorage() {
  try {
    if (typeof globalThis === 'undefined') return null
    const ls = globalThis.localStorage
    if (!ls || typeof ls.getItem !== 'function') return null
    // private-mode Safari throws on write even when the getter succeeds
    const probe = '__agrisathi_probe__'
    ls.setItem(probe, '1')
    ls.removeItem(probe)
    return ls
  } catch {
    return null
  }
}

function storage() {
  if (!storageWorks) return null
  const ls = rawStorage()
  if (!ls) {
    storageWorks = false
    return null
  }
  return ls
}

function emptyState() {
  return { version: 1, items: [], lastSyncAt: null, lastBatchId: null }
}

function normalizeState(state) {
  const base = emptyState()
  if (!state || typeof state !== 'object') return base
  return {
    version: 1,
    items: Array.isArray(state.items) ? state.items.filter((i) => i && i.id) : [],
    lastSyncAt: typeof state.lastSyncAt === 'string' ? state.lastSyncAt : null,
    lastBatchId: typeof state.lastBatchId === 'string' || typeof state.lastBatchId === 'number'
      ? state.lastBatchId
      : null,
  }
}

function readState() {
  if (memoryFallback) return normalizeState(memoryFallback)
  const ls = storage()
  if (!ls) {
    if (!memoryFallback) memoryFallback = emptyState()
    return normalizeState(memoryFallback)
  }
  try {
    const parsed = JSON.parse(ls.getItem(STORAGE_KEY) || 'null')
    return normalizeState(parsed)
  } catch {
    return emptyState()
  }
}

function writeState(state) {
  const next = normalizeState(state)
  const ls = storage()
  if (!ls) {
    memoryFallback = next
    return next
  }
  try {
    ls.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // quota or private-mode write failure: fall back to memory so nothing throws
    storageWorks = false
    memoryFallback = next
  }
  return next
}

function getState() {
  return readState()
}

function setState(state) {
  return writeState(state)
}

// ------------------------------------------------------------------ ids

export function newId() {
  try {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return crypto.randomUUID()
    }
  } catch {
    /* fall through to a hand-made id */
  }
  // A v4-shaped id without crypto: never unique-guaranteed, but good enough to key a queue.
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    const v = c === 'x' ? r : (r & 0x3) | 0x8
    return v.toString(16)
  })
}

function defaultDeviceLabel() {
  try {
    const ua = typeof navigator !== 'undefined' ? navigator.userAgent : ''
    if (/android/i.test(ua)) return 'Android browser'
    if (/iphone|ipad|ipod/i.test(ua)) return 'iOS browser'
    if (/firefox/i.test(ua)) return 'Firefox'
    if (/edg/i.test(ua)) return 'Edge'
    if (/chrome/i.test(ua)) return 'Chrome'
    if (/safari/i.test(ua)) return 'Safari'
  } catch {
    /* ignore */
  }
  return 'This browser'
}

// ------------------------------------------------------------------ queue

function sameId(a, b) {
  return String(a) === String(b)
}

/** Add one real API call to the queue. Returns the stored item (deduped by its id). */
export function enqueue({ resource, method = 'POST', path, payload = {}, label, client_mutation_id } = {}) {
  if (!path) throw new Error('A queued call needs a path to replay.')
  const cleanMethod = String(method).toUpperCase()
  const state = getState()
  const id = client_mutation_id || newId()
  const existing = state.items.find((i) => sameId(i.id, id))
  if (existing) return existing // idempotent: a re-typed note with the same id is not doubled

  const item = {
    id,
    resource: resource || '',
    method: cleanMethod,
    path,
    payload: payload && typeof payload === 'object' ? payload : {},
    label: (label || `${cleanMethod} ${path}`).slice(0, 160),
    createdAt: new Date().toISOString(),
    attempts: 0,
    failCount: 0,
    discarded: false,
    lastStatus: null,
    lastError: '',
  }
  state.items.push(item)
  setState(state)
  return item
}

/** Every queued item, newest first, including any that were auto-discarded after retries. */
export function list() {
  return getState()
    .items.slice()
    .sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)))
}

/** Items still owed to the server (not discarded). */
export function pending() {
  return getState().items.filter((i) => !i.discarded)
}

export function pendingCount() {
  return getState().items.filter((i) => !i.discarded).length
}

/** Drop a single item entirely - the user chose to discard it. */
export function discard(id) {
  const state = getState()
  const before = state.items.length
  state.items = state.items.filter((i) => !sameId(i.id, id))
  setState(state)
  return before - state.items.length > 0
}

export function clearQueue() {
  const state = getState()
  state.items = []
  setState(state)
  return true
}

export function getLastSyncAt() {
  return getState().lastSyncAt
}

export function getStats() {
  const state = getState()
  const items = state.items
  return {
    total: items.length,
    pending: items.filter((i) => !i.discarded).length,
    discarded: items.filter((i) => i.discarded).length,
    lastSyncAt: state.lastSyncAt,
    lastBatchId: state.lastBatchId,
  }
}

// ------------------------------------------------------------------ connectivity

export function isOnline() {
  try {
    if (typeof navigator !== 'undefined' && typeof navigator.onLine === 'boolean') {
      return navigator.onLine
    }
  } catch {
    /* ignore */
  }
  return true
}

/** Subscribe to online/offline changes. Returns an unsubscribe fn. Safe outside a browser. */
export function subscribeConnection(onChange) {
  try {
    if (typeof window === 'undefined' || typeof window.addEventListener !== 'function') {
      return () => {}
    }
    const online = () => onChange(true)
    const offline = () => onChange(false)
    window.addEventListener('online', online)
    window.addEventListener('offline', offline)
    return () => {
      window.removeEventListener('online', online)
      window.removeEventListener('offline', offline)
    }
  } catch {
    return () => {}
  }
}

// ------------------------------------------------------------------ replay

function applyResultToItem(state, id, mutate) {
  const item = state.items.find((i) => sameId(i.id, id))
  if (item) mutate(item)
}

/**
 * Replay the queue. `api` is the same axios instance the online pages use (with baseURL
 * .../api/v1 and the JWT interceptor). Returns a per-item outcome report.
 *
 * The flow is: register the batch (idempotent, the server tells us anything already applied
 * on another device), replay each still-owed call through its real endpoint, record each
 * outcome on the ledger, then finalise the batch. A call that 4xx's twice is marked discarded
 * so a permanently bad item cannot loop forever.
 */
export async function flush(api, { deviceLabel } = {}) {
  const state = getState()
  const toSend = state.items.filter((i) => !i.discarded)
  if (!api || toSend.length === 0) {
    return { batchId: null, skipped: true, offline: toSend.length > 0 && !api, applied: 0, failed: 0, stillPending: pendingCount(), results: [] }
  }

  const clientBatchId = newId()
  let batch = null
  let alreadyApplied = new Set()
  try {
    const reg = await api.post('/offline/batches/', {
      client_batch_id: clientBatchId,
      device_label: deviceLabel || defaultDeviceLabel(),
      mutations: toSend.map((i) => ({
        client_mutation_id: i.id,
        resource: i.resource,
        method: i.method,
        path: i.path,
        payload: i.payload,
      })),
    })
    batch = reg.data && reg.data.batch
    alreadyApplied = new Set(((reg.data && reg.data.already_applied) || []).map(String))
  } catch (err) {
    // Registration itself failed (most likely still offline): keep the whole queue intact.
    return {
      batchId: null,
      offline: true,
      error: (err && err.friendly && err.friendly.message) || 'Could not reach the server.',
      applied: 0,
      failed: 0,
      stillPending: pendingCount(),
      results: [],
    }
  }

  const results = []
  let applied = 0
  let failed = 0

  for (const item of toSend) {
    // The ledger already knows this one landed (another device synced it) - drop it locally.
    if (alreadyApplied.has(String(item.id))) {
      discard(item.id)
      results.push({ id: item.id, label: item.label, status: null, outcome: 'already-applied' })
      continue
    }

    let status = 0
    let ref = ''
    let error = ''
    let ok = false
    try {
      const resp = await api.request({
        url: item.path,
        method: item.method,
        data: item.method === 'GET' ? undefined : item.payload,
      })
      status = resp.status
      ok = status >= 200 && status < 300
      ref = resp && resp.data && resp.data.id != null ? String(resp.data.id) : ''
    } catch (err) {
      status = (err && err.response && err.response.status) || 0
      ref = err && err.response && err.response.data && err.response.data.id != null
        ? String(err.response.data.id)
        : ''
      error = ((err && err.friendly && err.friendly.message) || (err && err.message) || 'Request failed.').slice(0, 255)
    }

    // Tell the server how this replay went. Best-effort: a dropped record never loses the
    // queued item, it simply remains pending for the next sync.
    try {
      await api.post(`/offline/batches/${batch.id}/mutations/${item.id}/result/`, {
        result_status: status,
        result_ref: ref,
        error,
      })
    } catch {
      /* offline again mid-flush; the item stays in the queue */
    }

    if (ok) {
      discard(item.id)
      applied += 1
      results.push({ id: item.id, label: item.label, status, outcome: 'applied', ref })
      continue
    }

    failed += 1
    const isClientError = status >= 400 && status < 500
    const next = getState()
    applyResultToItem(next, item.id, (it) => {
      it.attempts += 1
      it.lastStatus = status
      it.lastError = error
      if (isClientError) {
        it.failCount += 1
        if (it.failCount >= MAX_4X_RETRY) it.discarded = true
      }
    })
    next.lastBatchId = batch.id
    setState(next)
    results.push({
      id: item.id,
      label: item.label,
      status,
      outcome: isClientError
        ? getState().items.find((i) => sameId(i.id, item.id))?.discarded
          ? 'discarded'
          : 'rejected'
        : 'retry',
      error,
    })
  }

  // Finalise the batch on the ledger so its status is derived, not assumed.
  try {
    await api.post(`/offline/batches/${batch.id}/complete/`, {})
  } catch {
    /* completion notice is optional; outcomes are already recorded */
  }

  const done = getState()
  done.lastSyncAt = new Date().toISOString()
  done.lastBatchId = batch.id
  setState(done)

  return {
    batchId: batch.id,
    offline: false,
    applied,
    failed,
    stillPending: pendingCount(),
    results,
  }
}

const offline = {
  STORAGE_KEY,
  MAX_4X_RETRY,
  enqueue,
  flush,
  list,
  pending,
  pendingCount,
  discard,
  clearQueue,
  getStats,
  getLastSyncAt,
  isOnline,
  subscribeConnection,
  newId,
  getState,
  setState,
}

export default offline
