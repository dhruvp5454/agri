/**
 * The signed-request pipeline: Bearer attachment, multipart uploads, and the 401
 * refresh-and-replay dance.
 *
 * These are the behaviours a farmer would only notice when they break: an upload that
 * silently loses its file, a session that logs out mid-form, or two panes on one screen
 * each hitting the refresh endpoint and invalidating each other's token. Both axios
 * instances are given a recording adapter, so nothing leaves the process and every
 * assertion reads the calls the transport layer actually saw.
 */
import { beforeEach, describe, expect, it } from 'vitest'
import axios from 'axios'
import { api, tokenStore } from './api'

const REFRESH_URL = '/auth/token/refresh/'

/** Every request the transport layer received, in order, with the headers it carried. */
let calls = []

/**
 * Install `handler(config, n)` as the transport for both `api` and the bare axios
 * instance used for the refresh call. `n` is 1-based so a handler can fail the first
 * attempt and succeed on the replay.
 */
function transport(handler) {
  const adapter = (config) => {
    calls.push({
      url: config.url,
      method: config.method,
      headers: { ...config.headers },
      body: config.data,
    })
    return new Promise((resolve, rejectPromise) => {
      setTimeout(() => {
        try {
          resolve(handler(config, calls.length))
        } catch (err) {
          rejectPromise(err)
        }
      }, 0)
    })
  }
  api.defaults.adapter = adapter
  axios.defaults.adapter = adapter
}

const responded = (config, data, status = 200) => ({
  data,
  status,
  statusText: 'OK',
  headers: {},
  config,
  request: {},
})

/** A rejected response shaped the way axios' own transport rejects it. */
function failed(config, status, data) {
  throw new axios.AxiosError(`HTTP ${status}`, 'ERR_BAD_REQUEST', config, {}, {
    status,
    statusText: 'Error',
    data,
    headers: {},
    config,
  })
}

/** The refresh answer, arriving on a later tick so concurrent callers must share it. */
function refreshed(config, access) {
  return responded({ ...config }, { access })
}

const refreshCalls = () => calls.filter((c) => String(c.url).includes(REFRESH_URL))

describe('the request interceptor', () => {
  beforeEach(() => {
    calls = []
    transport((config) => responded(config, { done: true }))
  })

  it('puts the stored access token in front of every call', async () => {
    tokenStore.set({ access: 'TOKEN-A' })
    await api.get('/notes/')
    expect(calls[0].headers.Authorization).toBe('Bearer TOKEN-A')
  })

  it('sends no Authorization header while nobody is signed in', async () => {
    await api.get('/public/trace-code/')
    expect(calls[0].headers.Authorization).toBeUndefined()
  })

  it('keeps the JSON content type for an ordinary body', async () => {
    await api.post('/notes/', { text: 'spray on Thursday' })
    expect(calls[0].headers['Content-Type']).toBe('application/json')
    // The transport sees the wire body, so this also proves the payload was serialised
    // rather than dropped.
    expect(JSON.parse(calls[0].body)).toEqual({ text: 'spray on Thursday' })
  })

  it('drops the JSON content type for FormData so an upload keeps its file', async () => {
    const file = new File(['crop report'], 'report.pdf', { type: 'application/pdf' })
    const form = new FormData()
    form.append('document', file)
    await api.post('/documents/', form)
    // Serialising FormData as JSON yields "{}" - the file vanishes without an error.
    expect(calls[0].headers['Content-Type']).not.toBe('application/json')
    expect(calls[0].body).toBe(form)
    expect(calls[0].body.get('document')).toBe(file)
  })
})

describe('the 401 refresh', () => {
  beforeEach(() => {
    calls = []
    tokenStore.set({ access: 'OLD', refresh: 'REFRESH-1' })
  })

  it('exchanges the refresh token, then replays the original request with the new access token', async () => {
    transport((config, n) => {
      if (config.url.includes(REFRESH_URL)) return refreshed(config, 'NEW')
      if (n === 1) return failed(config, 401, { detail: 'Given token not valid for this token type' })
      return responded(config, { results: [] })
    })

    const response = await api.get('/notes/')

    expect(response.data).toEqual({ results: [] })
    expect(refreshCalls()).toHaveLength(1)
    expect(refreshCalls()[0].body && JSON.parse(refreshCalls()[0].body)).toEqual({ refresh: 'REFRESH-1' })
    // The order is the proof: the page asked, the session was renewed, the page was answered.
    expect(calls.map((c) => (String(c.url).includes(REFRESH_URL) ? 'refresh' : 'notes'))).toEqual([
      'notes',
      'refresh',
      'notes',
    ])
    expect(calls[2].headers.Authorization).toBe('Bearer NEW')
    expect(tokenStore.access).toBe('NEW')
  })

  it('serves two simultaneous 401s with one refresh, not two', async () => {
    transport((config, n) => {
      if (config.url.includes(REFRESH_URL)) return refreshed(config, 'NEW')
      if (n <= 2) return failed(config, 401, { detail: 'expired' })
      return responded(config, { url: config.url })
    })

    const [a, b] = await Promise.all([api.get('/notes/'), api.get('/tasks/')])

    expect(refreshCalls()).toHaveLength(1)
    expect(a.data.url).toContain('/notes/')
    expect(b.data.url).toContain('/tasks/')
  })

  it('gives up instead of looping when the replay is rejected again', async () => {
    transport((config) =>
      config.url.includes(REFRESH_URL) ? refreshed(config, 'NEW') : failed(config, 401, { detail: 'still expired' }),
    )

    const error = await api.get('/notes/').then(
      () => null,
      (e) => e,
    )

    expect(refreshCalls()).toHaveLength(1)
    expect(error.friendly.status).toBe(401)
    expect(error.friendly.message).toBe('still expired')
  })

  it('signs the farmer out honestly when the refresh itself fails', async () => {
    transport((config) =>
      config.url.includes(REFRESH_URL)
        ? failed(config, 401, { detail: 'token blacklisted' })
        : failed(config, 401, { detail: 'expired' }),
    )
    const signedOut = []
    window.addEventListener('agrisathi:signed-out', () => signedOut.push(true))

    const error = await api.get('/notes/').then(
      () => null,
      (e) => e,
    )

    expect(signedOut).toEqual([true])
    expect(tokenStore.access).toBeNull()
    expect(tokenStore.refresh).toBeNull()
    expect(error.friendly.status).toBe(401)
  })

  it('does not try to refresh for an account that has no refresh token', async () => {
    localStorage.clear()
    tokenStore.set({ access: 'OLD' })
    transport((config) => failed(config, 401, { detail: 'expired' }))

    const error = await api.get('/notes/').then(
      () => null,
      (e) => e,
    )

    expect(refreshCalls()).toHaveLength(0)
    expect(tokenStore.access).toBe('OLD')
    expect(error.friendly.message).toBe('expired')
  })

  it('repeats what Django said instead of inventing a retry', async () => {
    transport((config) => failed(config, 500, { detail: 'boom' }))

    const error = await api.post('/irrigation/schedule/', {}).then(
      () => null,
      (e) => e,
    )

    expect(refreshCalls()).toHaveLength(0)
    expect(error.friendly.kind).toBe('http')
    expect(error.friendly.message).toBe('boom')
  })

  it('falls back to an honest sentence when a server error says nothing', async () => {
    transport((config) => failed(config, 502, ''))

    const error = await api.post('/irrigation/schedule/', {}).then(
      () => null,
      (e) => e,
    )

    expect(refreshCalls()).toHaveLength(0)
    expect(error.friendly.message).toBe('The server could not complete this request.')
  })
})

describe('a network that never answers', () => {
  beforeEach(() => {
    calls = []
  })

  it('turns an unreachable server into a request the page can explain', async () => {
    transport((config) => {
      throw new axios.AxiosError('Network Error', 'ERR_NETWORK', config, {}, undefined)
    })

    const error = await api.get('/mandi/prices/').then(
      () => null,
      (e) => e,
    )

    expect(error.friendly.kind).toBe('network')
    expect(error.friendly.status).toBe(0)
    expect(error.friendly.message).toContain('Cannot reach the AgriSathi server')
  })

  it('names a timeout as a timeout', async () => {
    transport((config) => {
      throw new axios.AxiosError('timeout of 30000ms exceeded', 'ECONNABORTED', config, {}, undefined)
    })

    const error = await api.get('/mandi/prices/').then(
      () => null,
      (e) => e,
    )

    expect(error.friendly.message).toBe('The request timed out. Please try again.')
  })

  it('hands a successful response through untouched', async () => {
    transport((config) => responded(config, { id: 7, status: 'draft' }, 201))
    const response = await api.post('/trace/batches/', { crop: 'gram' })
    expect(response.status).toBe(201)
    expect(response.data).toEqual({ id: 7, status: 'draft' })
  })
})

describe('the shared refresh promise', () => {
  beforeEach(() => {
    calls = []
    tokenStore.set({ access: 'OLD', refresh: 'REFRESH-1' })
  })

  it('fetches a new token again for a later 401 instead of reusing the settled promise', async () => {
    let issued = 0
    transport((config) => {
      if (config.url.includes(REFRESH_URL)) {
        issued += 1
        return refreshed(config, issued === 1 ? 'NEW' : 'NEWEST')
      }
      // Django refuses a stale access token; any other token is accepted.
      return String(config.headers?.Authorization) === 'Bearer OLD'
        ? failed(config, 401, { detail: 'expired' })
        : responded(config, { ok: true })
    })

    await api.get('/notes/')
    expect(tokenStore.access).toBe('NEW')

    // The access token goes stale again later in the same session.
    tokenStore.set({ access: 'OLD' })
    await api.get('/tasks/')
    expect(refreshCalls()).toHaveLength(2)
    expect(tokenStore.access).toBe('NEWEST')
  })

  it('does not leave a failed refresh cached for the next request', async () => {
    let refreshAttempts = 0
    transport((config) => {
      if (config.url.includes(REFRESH_URL)) {
        refreshAttempts += 1
        if (refreshAttempts === 1) return failed(config, 401, { detail: 'blacklisted' })
        return refreshed(config, 'NEW')
      }
      return failed(config, 401, { detail: 'expired' })
    })

    await api.get('/notes/').catch(() => null)
    expect(refreshAttempts).toBe(1)

    tokenStore.set({ access: 'OLD', refresh: 'REFRESH-1' })
    await api.get('/notes/').catch(() => null)
    expect(refreshAttempts).toBe(2)
  })

  it('keeps working after a sign-out so the next login is not poisoned', async () => {
    tokenStore.clear()
    transport((config) => responded(config, { results: [] }))
    const response = await api.get('/notes/')
    expect(response.data).toEqual({ results: [] })
  })
})
