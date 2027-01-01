/**
 * useList: the search-box, filter-chip and pagination behaviour shared by every table in
 * the app (mandi prices, bookings, listings, audit events).
 *
 * The rule these lock down is the one farmers actually feel: typing must not fire a
 * request per keystroke, changing a filter must not leave you on page 7 of an empty
 * result set, and "no results" must be told apart from "the server never answered".
 */
import { describe, expect, it, vi } from 'vitest'
import { act, renderHook, waitFor } from '@testing-library/react'
import { useList } from './useList'

const pageOf = (results, count) => ({ results, count, next: null, previous: null })

describe('useList', () => {
  it('asks for the first page in the size the table shows', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([{ id: 1 }], 1)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(fetcher).toHaveBeenCalledWith({ page: 1, page_size: 20, search: undefined })
    expect(result.current.rows).toEqual([{ id: 1 }])
    expect(result.current.count).toBe(1)
  })

  it('honours a smaller page size for a compact table', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
    renderHook(() => useList(fetcher, { debounce: 0, pageSize: 5 }))

    await waitFor(() => expect(fetcher).toHaveBeenCalled())
    expect(fetcher.mock.calls[0][0].page_size).toBe(5)
  })

  it('sends the initial filters through to the server', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
    renderHook(() => useList(fetcher, { debounce: 0, initialFilters: { crop: 'cotton', district: 'Rajkot' } }))

    await waitFor(() => expect(fetcher).toHaveBeenCalled())
    expect(fetcher.mock.calls[0][0]).toMatchObject({ crop: 'cotton', district: 'Rajkot' })
  })

  it('turns a failed request into an error the page can show', async () => {
    const err = Object.assign(new Error('down'), { friendly: { message: 'Cannot reach the AgriSathi server.', kind: 'network' } })
    const fetcher = vi.fn(() => Promise.reject(err))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.error.message).toBe('Cannot reach the AgriSathi server.')
    expect(result.current.rows).toEqual([])
    expect(result.current.count).toBe(0)
  })

  it('shows the error and no rows when a reload fails, instead of stale data', async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(pageOf([{ id: 1 }], 1))
      .mockRejectedValueOnce(Object.assign(new Error('x'), { friendly: { message: 'nope' } }))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))

    await waitFor(() => expect(result.current.rows).toHaveLength(1))
    await act(async () => {
      result.current.reload()
    })

    await waitFor(() => expect(result.current.error).toBeTruthy())
    expect(result.current.rows).toEqual([])
  })

  it('moves pages by asking for the next slice', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([{ id: 2 }], 40)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))
    await waitFor(() => expect(result.current.loading).toBe(false))

    await act(async () => {
      result.current.setPage(2)
    })
    await waitFor(() => expect(fetcher).toHaveBeenLastCalledWith({ page: 2, page_size: 20, search: undefined }))
    expect(result.current.page).toBe(2)
  })

  it('only asks the server once the typing stops', async () => {
    vi.useFakeTimers()
    try {
      const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
      const { result } = renderHook(() => useList(fetcher, { debounce: 350 }))
      await act(async () => {
        vi.advanceTimersByTimeAsync(0)
      })
      expect(fetcher).toHaveBeenCalledTimes(1)

      await act(async () => {
        result.current.setSearch('cot')
      })
      await act(async () => {
        vi.advanceTimersByTime(150)
      })
      expect(fetcher).toHaveBeenCalledTimes(1)

      await act(async () => {
        result.current.setSearch('cotton')
      })
      await act(async () => {
        vi.advanceTimersByTime(350)
      })
      await act(async () => {
        await vi.runOnlyPendingTimersAsync()
      })

      const last = fetcher.mock.calls.at(-1)[0]
      expect(last.search).toBe('cotton')
      expect(fetcher).toHaveBeenCalledTimes(2)
    } finally {
      vi.useRealTimers()
    }
  })

  it('goes back to page 1 when the search changes', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))

    await act(async () => {
      result.current.setPage(4)
    })
    await waitFor(() => expect(fetcher).toHaveBeenLastCalledWith({ page: 4, page_size: 20, search: undefined }))

    await act(async () => {
      result.current.setSearch('gram')
    })
    await waitFor(() => expect(fetcher).toHaveBeenLastCalledWith({ page: 1, page_size: 20, search: 'gram' }))
    expect(result.current.page).toBe(1)
  })

  it('drops a filter that was cleared rather than asking for crop=""', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))
    await waitFor(() => expect(result.current.loading).toBe(false))

    await act(async () => {
      result.current.setFilter('crop', 'onion')
    })
    await waitFor(() => expect(fetcher).toHaveBeenLastCalledWith(expect.objectContaining({ crop: 'onion' })))

    await act(async () => {
      result.current.setFilter('crop', '')
    })
    await waitFor(() => expect(result.current.filters.crop).toBeUndefined())
    expect(fetcher).toHaveBeenLastCalledWith(expect.not.objectContaining({ crop: expect.anything() }))
  })

  it('applies several filters at once and forgets the blanks', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0, initialFilters: { crop: 'cotton' } }))
    await waitFor(() => expect(result.current.loading).toBe(false))

    await act(async () => {
      result.current.setFilterBatch({ district: 'Kutch', crop: '', from: null, to: undefined })
    })

    await waitFor(() => expect(result.current.filters).toEqual({ district: 'Kutch' }))
    await waitFor(() => expect(fetcher).toHaveBeenLastCalledWith(expect.objectContaining({ district: 'Kutch' })))
  })

  it('repeats the same request when reload is pressed', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([{ id: 1 }], 1)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))
    await waitFor(() => expect(result.current.loading).toBe(false))

    await act(async () => {
      result.current.reload()
    })
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2))
    expect(fetcher.mock.calls[1][0]).toEqual(fetcher.mock.calls[0][0])
  })

  it('exposes the current query so a link or CSV export matches the table', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))
    await waitFor(() => expect(result.current.loading).toBe(false))

    await act(async () => {
      result.current.setFilter('status', 'pending')
    })
    await act(async () => {
      result.current.setPage(3)
    })

    expect(result.current.pageParams).toEqual({ page: 3, search: undefined, status: 'pending' })
  })

  it('reports an empty result as empty, not as a failure', async () => {
    const fetcher = vi.fn(() => Promise.resolve(pageOf([], 0)))
    const { result } = renderHook(() => useList(fetcher, { debounce: 0 }))

    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.error).toBeNull()
    expect(result.current.rows).toEqual([])
    expect(result.current.count).toBe(0)
  })

  it('does not repopulate a table the farmer already left', async () => {
    let resolveLate
    const fetcher = vi.fn(() => new Promise((r) => { resolveLate = r }))
    const { result, unmount } = renderHook(() => useList(fetcher, { debounce: 0 }))
    const first = result.current.rows

    unmount()
    await act(async () => {
      resolveLate(pageOf([{ id: 9 }], 1))
      await Promise.resolve()
    })

    expect(first).toEqual([])
  })
})
