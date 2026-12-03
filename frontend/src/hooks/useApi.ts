import { useCallback, useEffect, useState } from 'react'
import { apiGet, buildUrl, type Params } from '../services/api'

/** GET a resource; refetches when path/params change and keeps old data visible while loading. */
export function useApi<T>(path: string, params: Params = {}) {
  const url = buildUrl(path, params)
  const [state, setState] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setState((s) => ({ data: s.data, loading: true }))
    apiGet<T>(url, controller.signal)
      .then((data) => setState({ data, loading: false }))
      .catch((e: Error) => {
        if (!controller.signal.aborted) setState({ error: e.message, loading: false })
      })
    return () => controller.abort()
  }, [url, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { ...state, reload }
}
