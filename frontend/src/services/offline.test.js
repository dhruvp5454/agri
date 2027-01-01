import { beforeEach, describe, expect, it } from 'vitest'
import {
  MAX_4X_RETRY,
  STORAGE_KEY,
  clearQueue,
  discard,
  enqueue,
  flush,
  getStats,
  list,
  newId,
  pending,
  pendingCount,
} from './offline'

function seed(item) {
  return enqueue({ resource: 'tasks', path: '/tasks/', label: 'Water the nursery', ...item })
}

/** The smallest thing that satisfies what flush() calls: post() and request(). */
function fakeApi({ register, replay, result }) {
  const calls = { posted: [], requested: [] }
  return {
    calls,
    async post(url, body) {
      calls.posted.push({ url, body })
      if (url === '/offline/batches/') {
        if (register?.throw) throw register.throw
        return { data: { batch: { id: register?.id ?? 7 }, already_applied: register?.alreadyApplied ?? [] } }
      }
      return { data: {} }
    },
    async request(config) {
      calls.requested.push(config)
      const outcome = typeof replay === 'function' ? replay(config) : replay
      if (outcome?.throw) throw outcome.throw
      return { status: outcome?.status ?? 201, data: outcome?.data ?? { id: 99 } }
    },
    ...(result ? {} : {}),
  }
}

beforeEach(() => {
  localStorage.clear()
})

describe('newId', () => {
  it('produces v4-shaped ids that do not repeat', () => {
    const ids = Array.from({ length: 200 }, () => newId())
    expect(new Set(ids).size).toBe(200)
    for (const id of ids) expect(id).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
  })
})

describe('enqueue', () => {
  it('refuses to park a call with no path to replay', () => {
    expect(() => enqueue({ resource: 'tasks' })).toThrow(/needs a path/)
  })

  it('normalises the method and defaults the label to the call itself', () => {
    const item = enqueue({ path: '/notes/', method: 'post', payload: { text: 'Leaf curl' } })
    expect(item.method).toBe('POST')
    expect(item.label).toBe('POST /notes/')
    expect(item.attempts).toBe(0)
    expect(item.discarded).toBe(false)
  })

  it('caps a long label instead of storing an unbounded string', () => {
    const item = enqueue({ path: '/notes/', label: 'x'.repeat(400) })
    expect(item.label).toHaveLength(160)
  })

  it('applies the same client mutation id twice only once', () => {
    // A re-typed note that is still queued must not double-post when the signal returns.
    enqueue({ path: '/notes/', client_mutation_id: 'same-id', payload: { text: 'first' } })
    const again = enqueue({ path: '/notes/', client_mutation_id: 'same-id', payload: { text: 'retyped' } })
    expect(pendingCount()).toBe(1)
    expect(again.payload.text).toBe('first')
  })

  it('keeps a non-object payload from corrupting the queue', () => {
    const item = enqueue({ path: '/notes/', payload: 'not-an-object' })
    expect(item.payload).toEqual({})
  })
})

describe('the queue view', () => {
  it('lists newest first', () => {
    // Timestamps written directly, because two enqueue calls in the same millisecond tie
    // and a tie says nothing about the ordering the screen depends on.
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        version: 1,
        items: [
          { id: 'old', path: '/notes/', createdAt: '2026-10-25T10:00:00.000Z' },
          { id: 'new', path: '/tasks/', createdAt: '2026-10-25T11:00:00.000Z' },
        ],
        lastSyncAt: null,
        lastBatchId: null,
      }),
    )
    expect(list().map((i) => i.id)).toEqual(['new', 'old'])
  })

  it('counts only what is still owed to the server', () => {
    enqueue({ path: '/notes/', client_mutation_id: 'a' })
    enqueue({ path: '/tasks/', client_mutation_id: 'b' })
    discard('a')
    expect(pending().map((i) => i.id)).toEqual(['b'])
    expect(pendingCount()).toBe(1)
    // A farmer discarding a note deletes the row outright; the `discarded` flag below is
    // reserved for a mutation the server rejected twice, which stays visible for explanation.
    expect(list()).toHaveLength(1)
  })

  it('discards an id and reports whether anything went', () => {
    enqueue({ path: '/notes/', client_mutation_id: 'x' })
    expect(discard('x')).toBe(true)
    expect(discard('x')).toBe(false)
    expect(discard('never-existed')).toBe(false)
  })

  it('reports stats that add up', async () => {
    enqueue({ path: '/tasks/', client_mutation_id: 'doomed' })
    const rejected = { throw: { response: { status: 400 }, friendly: { message: 'Please correct the highlighted fields.' } } }
    await flush(fakeApi({ register: {}, replay: rejected }), { deviceLabel: 'Test' })
    await flush(fakeApi({ register: { id: 9 }, replay: rejected }), { deviceLabel: 'Test' })
    // A call the server accepted is removed from the queue entirely, so the live half of the
    // ledger is added after the sync rather than replayed by it.
    enqueue({ path: '/notes/', client_mutation_id: 'keep' })
    const stats = getStats()
    expect(stats.total).toBe(2)
    expect(stats.pending).toBe(1)
    expect(stats.discarded).toBe(1)
    expect(stats.pending + stats.discarded).toBe(stats.total)
    expect(stats.lastSyncAt).toMatch(/^\d{4}-/)
    expect(stats.lastBatchId).toBe(9)
  })

  it('clears everything', () => {
    enqueue({ path: '/notes/' })
    expect(clearQueue()).toBe(true)
    expect(getStats().total).toBe(0)
  })
})

describe('stored state', () => {
  it('survives a hand-edited or truncated payload by starting empty', () => {
    localStorage.setItem(STORAGE_KEY, '{"items": [{"id":"a"}')
    expect(list()).toEqual([])
    expect(() => enqueue({ path: '/notes/' })).not.toThrow()
  })

  it('drops stored rows with no id rather than throwing on them', () => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: 1, items: [{ id: 'ok', path: '/notes/' }, null, { path: '/no-id/' }] }))
    expect(list().map((i) => i.id)).toEqual(['ok'])
  })

  it('writes under the versioned key this app owns', () => {
    enqueue({ path: '/notes/', client_mutation_id: 'k' })
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY))
    expect(raw.version).toBe(1)
    expect(raw.items).toHaveLength(1)
    seed()
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)).items).toHaveLength(2)
  })
})

describe('flush', () => {
  it('does nothing when the queue is empty', async () => {
    const out = await flush(fakeApi({ register: {} }), { deviceLabel: 'Test' })
    expect(out.skipped).toBe(true)
    expect(out.batchId).toBeNull()
  })

  it('stays honest when there is a queue but no reachable server', async () => {
    enqueue({ path: '/notes/', client_mutation_id: 'a' })
    const out = await flush(null)
    expect(out.offline).toBe(true)
    expect(out.stillPending).toBe(1)
    expect(pendingCount()).toBe(1)
  })

  it('removes an item once the server accepts it', async () => {
    enqueue({ path: '/notes/', client_mutation_id: 'a' })
    const api = fakeApi({ register: {}, replay: { status: 201, data: { id: 42 } } })
    const out = await flush(api, { deviceLabel: 'Android browser' })
    expect(out.applied).toBe(1)
    expect(out.failed).toBe(0)
    expect(out.results[0].outcome).toBe('applied')
    expect(out.results[0].ref).toBe('42')
    expect(pendingCount()).toBe(0)
    expect(out.stillPending).toBe(0)
    expect(getStats().lastSyncAt).toMatch(/^\d{4}-/)
    expect(api.calls.requested[0]).toMatchObject({ url: '/notes/', method: 'POST' })
    expect(api.calls.posted.some((c) => c.url === '/offline/batches/')).toBe(true)
    expect(api.calls.posted.some((c) => c.url.endsWith('/complete/'))).toBe(true)
  })

  it('replays a GET without a body', async () => {
    enqueue({ path: '/notes/?search=onion', method: 'GET', client_mutation_id: 'g' })
    const api = fakeApi({ register: {}, replay: { status: 200, data: {} } })
    await flush(api)
    expect(api.calls.requested[0].data).toBeUndefined()
  })

  it('stops retrying a mutation that 4xxes twice, not before', async () => {
    enqueue({ path: '/notes/', client_mutation_id: 'bad' })
    const rejected = { throw: { response: { status: 400, data: { note: ['too long'] } }, friendly: { message: 'Please correct the highlighted fields.' } } }

    const first = await flush(fakeApi({ register: {}, replay: rejected }), { deviceLabel: 'Test' })
    expect(first.results[0].outcome).toBe('rejected')
    expect(first.failed).toBe(1)
    expect(pendingCount()).toBe(1) // one strike is allowed: it may be a transient validation race

    const second = await flush(fakeApi({ register: { id: 8 }, replay: rejected }), { deviceLabel: 'Test' })
    expect(second.results[0].outcome).toBe('discarded')
    expect(pendingCount()).toBe(0)
    expect(MAX_4X_RETRY).toBe(2)
    expect(list()[0].failCount).toBe(2)
    expect(list()[0].lastStatus).toBe(400)
  })

  it('keeps a server-side failure queued for the next sync', async () => {
    enqueue({ path: '/notes/', client_mutation_id: 'srv' })
    const boom = { throw: { response: { status: 503 }, friendly: { message: 'The server could not complete this request.' } } }
    const out = await flush(fakeApi({ register: {}, replay: boom }), { deviceLabel: 'Test' })
    expect(out.results[0].outcome).toBe('retry')
    expect(pendingCount()).toBe(1)
    expect(list()[0].failCount).toBe(0) // a 5xx is not the farmer's mistake
    expect(list()[0].attempts).toBe(1)
  })

  it('drops what another device already synced without sending it again', async () => {
    enqueue({ path: '/notes/', client_mutation_id: 'dup' })
    const api = fakeApi({ register: { alreadyApplied: ['dup'] }, replay: { status: 201 } })
    const out = await flush(api, { deviceLabel: 'Test' })
    expect(out.results[0].outcome).toBe('already-applied')
    expect(api.calls.requested).toHaveLength(0)
    expect(out.applied).toBe(0)
    expect(pendingCount()).toBe(0)
  })

  it('leaves the whole queue intact when the batch cannot even be registered', async () => {
    enqueue({ path: '/notes/', client_mutation_id: 'a' })
    enqueue({ path: '/tasks/', client_mutation_id: 'b' })
    const api = fakeApi({ register: { throw: { friendly: { message: 'Cannot reach the AgriSathi server.' } } } })
    const out = await flush(api, { deviceLabel: 'Test' })
    expect(out.offline).toBe(true)
    expect(out.error).toBe('Cannot reach the AgriSathi server.')
    expect(out.applied).toBe(0)
    expect(pendingCount()).toBe(2)
  })

  it('records the batch id it was given so a second device can reconcile', async () => {
    enqueue({ path: '/notes/', client_mutation_id: 'a' })
    await flush(fakeApi({ register: { id: 1234 }, replay: { status: 201 } }), { deviceLabel: 'Test' })
    expect(getStats().lastBatchId).toBe(1234)
  })
})
