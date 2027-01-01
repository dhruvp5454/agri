import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Runs an async loader and exposes { data, loading, error, reload }.
 * Pages use this instead of ad-hoc useEffect blocks so every screen gets
 * loading, error and retry states consistently.
 */
export function useApi(loader, deps = [], { skip = false, initialData = null } = {}) {
  const [data, setData] = useState(initialData)
  const [loading, setLoading] = useState(!skip)
  const [error, setError] = useState(null)
  const mounted = useRef(true)
  const loaderRef = useRef(loader)
  loaderRef.current = loader

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  const run = useCallback(async () => {
    if (skip) {
      setLoading(false)
      return
    }
    setLoading(true)
    setError(null)
    try {
      const result = await loaderRef.current()
      if (mounted.current) setData(result)
    } catch (err) {
      if (mounted.current) setError(err.friendly || { message: err.message || 'Something went wrong.', errors: {} })
    } finally {
      if (mounted.current) setLoading(false)
    }
  }, [skip])

  useEffect(() => {
    run()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run, ...deps])

  return { data, loading, error, reload: run, setData }
}

export function useDebounced(value, delay = 400) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(id)
  }, [value, delay])
  return debounced
}
