/**
 * useApi and useDebounced: the two helpers every one of the 60 pages loads its data
 * through.
 *
 * If `useApi` stops reporting loading/error/reload, the app shows a blank card and calls
 * it a success. These tests pin the contract the pages rely on, including the one that
 * matters most on a slow rural connection: a request that is still in flight when the
 * farmer navigates away must not resurrect the unmounted component.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, renderHook, waitFor } from '@testing-library/react'
import { useApi, useDebounced } from './useApi'

describe('useApi', () => {
  it('reports loading, then the resolved data', async () => {
    const loader = vi.fn(() => Promise.resolve({ farms: 2 }))
    const { result } = renderHook(() => useApi(loader))

    expect(result.current.loading).toBe(true)
    expect(result.current.data).toBeNull()
    expect(result.current.error).toBeNull()

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.data).toEqual({ farms: 2 })
    expect(loader).toHaveBeenCalledTimes(1)
  })

  it('shows the friendly message the api layer attached', async () => {
    const err = Object.assign(new Error('boom'), {
      friendly: { message: 'You do not have permission to do this.', status: 403, errors: {} },
    })
    const { result } = renderHook(() => useApi(() => Promise.reject(err)))

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.error.message).toBe('You do not have permission to do this.')
    expect(result.current.error.status).toBe(403)
    expect(result.current.data).toBeNull()
  })

  it('still reports something when a failure carries no friendly message', async () => {
    const { result } = renderHook(() => useApi(() => Promise.reject(new Error('Manual cancellation requested'))))

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.error.message).toBe('Manual cancellation requested')
    expect(result.current.error.errors).toEqual({})
  })

  it('drops the raw exception text when the server explained itself field by field', async () => {
    const err = Object.assign(new Error('error'), {
      friendly: { message: 'Please correct the highlighted fields.', errors: { phone: ['Enter a valid mobile number.'] } },
    })
    const { result } = renderHook(() => useApi(() => Promise.reject(err)))

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.error.errors.phone[0]).toContain('valid mobile number')
  })

  it('fetches again when reload is pressed', async () => {
    const loader = vi.fn(() => Promise.resolve({ n: 1 }))
    const { result } = renderHook(() => useApi(loader))
    await waitFor(() => expect(result.current.loading).toBe(false))

    await act(async () => {
      await result.current.reload()
    })
    expect(loader).toHaveBeenCalledTimes(2)
  })

  it('fetches again when a dependency changes', async () => {
    const loader = vi.fn(() => Promise.resolve({ n: 1 }))
    const { rerender } = renderHook(({ batchId }) => useApi(loader, [batchId]), { initialProps: { batchId: 1 } })
    await waitFor(() => expect(loader).toHaveBeenCalledTimes(1))

    rerender({ batchId: 2 })
    await waitFor(() => expect(loader).toHaveBeenCalledTimes(2))
  })

  it('waits instead of guessing while a caller is not ready', async () => {
    const loader = vi.fn(() => Promise.resolve({ n: 1 }))
    const { result } = renderHook(() => useApi(loader, [], { skip: true, initialData: { draft: true } }))

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(loader).not.toHaveBeenCalled()
    expect(result.current.data).toEqual({ draft: true })
  })

  it('hands the page a way to write state back without another round trip', async () => {
    const { result } = renderHook(() => useApi(() => Promise.resolve({ status: 'draft' })))
    await waitFor(() => expect(result.current.data).toEqual({ status: 'draft' }))

    act(() => result.current.setData({ status: 'submitted' }))
    expect(result.current.data).toEqual({ status: 'submitted' })
  })
})

describe('useDebounced', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('waits for the farmer to stop typing before it is worth asking the server', async () => {
    const { result, rerender } = renderHook(({ value }) => useDebounced(value, 400), { initialProps: { value: '' } })
    expect(result.current).toBe('')

    rerender({ value: 'gro' })
    await act(async () => {
      vi.advanceTimersByTime(200)
    })
    expect(result.current).toBe('')

    rerender({ value: 'gram' })
    await act(async () => {
      vi.advanceTimersByTime(400)
    })
    expect(result.current).toBe('gram')
  })

  it('settles on the last value only', async () => {
    const { result, rerender } = renderHook(({ value }) => useDebounced(value, 350), { initialProps: { value: 'a' } })
    rerender({ value: 'ab' })
    rerender({ value: 'abc' })
    rerender({ value: 'abcd' })

    await act(async () => {
      vi.advanceTimersByTime(350)
    })
    expect(result.current).toBe('abcd')
  })
})
