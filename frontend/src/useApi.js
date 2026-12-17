import { useCallback, useEffect, useRef, useState } from 'react'

// Loads data, reloads it every `every` milliseconds, and reports errors.
// `load` must be wrapped in useCallback, so it only changes when its inputs do.
export function useApi(load, every = 10000) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const latestRequest = useRef(0)

  const reload = useCallback(async () => {
    // If the user switches endpoint while a request is still running, the old
    // answer may arrive last. The number lets us ignore it.
    const thisRequest = ++latestRequest.current
    try {
      const result = await load()
      if (thisRequest === latestRequest.current) {
        setData(result)
        setError('')
      }
    } catch (problem) {
      if (thisRequest === latestRequest.current) setError(problem.message)
    }
  }, [load])

  useEffect(() => {
    reload()
    const timer = setInterval(reload, every)
    return () => {
      clearInterval(timer)
      latestRequest.current++ // ignore anything still on its way
    }
  }, [reload, every])

  return { data, error, reload }
}
