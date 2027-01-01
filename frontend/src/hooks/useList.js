import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useDebounced } from './useApi'

/**
 * List-page state: search (debounced), filters, page number, and a reload token.
 * `fetcher({ page, search, ...filters })` must return { results, count, next, previous }.
 */
export function useList(fetcher, { initialFilters = {}, pageSize = 20, debounce = 350 } = {}) {
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState(initialFilters)
  const [page, setPage] = useState(1)
  const [token, setToken] = useState(0)
  const [state, setState] = useState({ data: { results: [], count: 0 }, loading: true, error: null })
  const debouncedSearch = useDebounced(search, debounce)
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher

  useEffect(() => {
    setPage(1)
  }, [debouncedSearch, filters])

  useEffect(() => {
    let cancelled = false
    setState((s) => ({ ...s, loading: true, error: null }))
    fetcherRef
      .current({ page, page_size: pageSize, search: debouncedSearch || undefined, ...filters })
      .then((data) => {
        if (!cancelled) setState({ data, loading: false, error: null })
      })
      .catch((err) => {
        if (!cancelled) setState({ data: { results: [], count: 0 }, loading: false, error: err.friendly || err })
      })
    return () => {
      cancelled = true
    }
  }, [page, debouncedSearch, filters, token, pageSize])

  const setFilter = useCallback((key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value === '' ? undefined : value }))
  }, [])

  const setFilterBatch = useCallback((patch) => {
    setFilters((prev) => {
      const next = { ...prev, ...patch }
      Object.keys(next).forEach((k) => {
        if (next[k] === '' || next[k] === null || next[k] === undefined) delete next[k]
      })
      return next
    })
  }, [])

  const reload = useCallback(() => setToken((t) => t + 1), [])

  const pageParams = useMemo(
    () => ({ page, search: debouncedSearch || undefined, ...filters }),
    [page, debouncedSearch, filters],
  )

  return {
    search,
    setSearch,
    filters,
    setFilter,
    setFilterBatch,
    page,
    setPage,
    reload,
    pageParams,
    rows: state.data?.results ?? [],
    count: state.data?.count ?? 0,
    next: state.data?.next,
    previous: state.data?.previous,
    loading: state.loading,
    error: state.error,
  }
}
