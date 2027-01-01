import { describe, expect, it } from 'vitest'
import {
  API_BASE_URL,
  buildQuery,
  djangoAdminUrl,
  normalizeError,
  toFormData,
  tokenStore,
  unwrapList,
} from './api'

function httpError(status, data) {
  return { response: { status, data } }
}

describe('normalizeError', () => {
  it('calls a missing server what it is, instead of surfacing a raw axios code', () => {
    const err = normalizeError({ code: 'ERR_NETWORK' })
    expect(err.kind).toBe('network')
    expect(err.status).toBe(0)
    expect(err.message).toContain('Cannot reach the AgriSathi server')
    expect(err.errors).toEqual({})
  })

  it('separates a timeout from an unreachable backend', () => {
    expect(normalizeError({ code: 'ECONNABORTED' }).message).toContain('timed out')
  })

  it('translates the statuses a farmer can actually hit', () => {
    expect(normalizeError(httpError(404, {})).message).toBe('Not found.')
    expect(normalizeError(httpError(403, {})).message).toContain('permission')
    expect(normalizeError(httpError(400, {})).message).toContain('highlighted fields')
    expect(normalizeError(httpError(500, {})).message).toContain('could not complete')
    expect(normalizeError(httpError(418, {})).message).toBe('Request failed.')
  })

  it('marks a 503 as unavailable so the screen can say "not configured" rather than "error"', () => {
    const err = normalizeError(httpError(503, { detail: 'Weather provider is not configured.' }))
    expect(err.kind).toBe('unavailable')
    expect(err.message).toBe('Weather provider is not configured.')
  })

  it('reads the AgriSathi error envelope for message and per-field errors', () => {
    const err = normalizeError(
      httpError(400, { success: false, error: { message: 'Please correct the form.', errors: { location: ['This field is required.'] } } }),
    )
    expect(err.message).toBe('Please correct the form.')
    expect(err.errors).toEqual({ location: ['This field is required.'] })
  })

  it('falls back to the bare DRF field dictionary when there is no envelope', () => {
    const err = normalizeError(httpError(400, { username: ['A user with that username already exists.'] }))
    expect(err.errors).toEqual({ username: ['A user with that username already exists.'] })
    expect(err.message).toBe('Please correct the highlighted fields.')
  })
})

describe('unwrapList', () => {
  it('treats a bare JSON array as one unpaginated page', () => {
    const out = unwrapList([{ id: 1 }, { id: 2 }])
    expect(out).toEqual({ results: [{ id: 1 }, { id: 2 }], count: 2, next: null, previous: null })
  })

  it('keeps the pagination links DRF sends', () => {
    const out = unwrapList({ results: [{ id: 1 }], count: 57, next: 'x?page=2', previous: null })
    expect(out.count).toBe(57)
    expect(out.next).toBe('x?page=2')
    expect(out.previous).toBeNull()
  })

  it('derives a count when a paginated payload omits one', () => {
    expect(unwrapList({ results: [{ id: 1 }, { id: 2 }] }).count).toBe(2)
  })

  it('answers an empty or absent payload with an empty list, never undefined', () => {
    expect(unwrapList(null)).toEqual({ results: [], count: 0, next: null, previous: null })
    expect(unwrapList({}).results).toEqual([])
  })
})

describe('buildQuery', () => {
  it('drops the empty values a cleared filter leaves behind', () => {
    expect(buildQuery({ page: 2, search: '', crop: null, state: undefined, q: 'onion' })).toBe('page=2&q=onion')
  })

  it('encodes spaces and keeps zero as a real value', () => {
    expect(buildQuery({ search: 'green gram', page: 0 })).toContain('search=green+gram')
    expect(buildQuery({ page: 0 })).toBe('page=0')
  })

  it('returns an empty string when there is nothing to send', () => {
    expect(buildQuery({})).toBe('')
    expect(buildQuery(undefined)).toBe('')
  })
})

describe('toFormData', () => {
  it('skips the fields an optional form left blank', () => {
    const form = toFormData({ name: 'Onion', quantity: 0, note: '', photo: null })
    expect([...form.keys()]).toEqual(['name', 'quantity'])
    expect(form.get('name')).toBe('Onion')
  })

  it('accepts a file as a field value', () => {
    const form = toFormData({ photo: new File(['x'], 'leaf.jpg', { type: 'image/jpeg' }) })
    expect(form.get('photo')).toBeInstanceOf(File)
  })
})

describe('djangoAdminUrl', () => {
  it('builds an absolute link on the API origin for a relative admin path', () => {
    const url = djangoAdminUrl('auth/user/5/change/')
    expect(url).toBe(`${new URL(API_BASE_URL).origin}/django/admin/auth/user/5/change/`)
  })

  it('accepts a path that already carries the /django/admin prefix', () => {
    expect(djangoAdminUrl('/django/admin/auth/user/')).toContain('/django/admin/auth/user/')
    expect(djangoAdminUrl('/django/admin/auth/user/').split('/django/admin').length).toBe(2)
  })

  it('defaults to the admin index', () => {
    expect(djangoAdminUrl()).toMatch(/\/django\/admin\/$/)
  })
})

describe('tokenStore', () => {
  it('stores and clears the pair under the AgriSathi keys', () => {
    tokenStore.set({ access: 'A', refresh: 'R' })
    expect(tokenStore.access).toBe('A')
    expect(localStorage.getItem('agrisathi_access')).toBe('A')
    expect(localStorage.getItem('agrisathi_refresh')).toBe('R')
    tokenStore.clear()
    expect(tokenStore.access).toBeNull()
    expect(tokenStore.refresh).toBeNull()
  })

  it('leaves an existing token alone when handed an empty one', () => {
    tokenStore.set({ access: 'A', refresh: 'R' })
    tokenStore.set({ access: null, refresh: undefined })
    expect(tokenStore.access).toBe('A')
    tokenStore.clear()
  })
})
