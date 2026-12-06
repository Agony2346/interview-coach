import { useCallback, useEffect, useRef, useState } from 'react'

export function usePoll<T>(fetcher: () => Promise<T>, intervalMs = 2000) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string>('')
  const timer = useRef<number>()
  const alive = useRef(true)

  const refresh = useCallback(async () => {
    try {
      const value = await fetcher()
      if (alive.current) {
        setData(value)
        setError('')
      }
    } catch (err) {
      if (alive.current) setError(err instanceof Error ? err.message : String(err))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetcher])

  useEffect(() => {
    alive.current = true
    refresh()
    timer.current = window.setInterval(refresh, intervalMs)
    const onFocus = () => refresh()
    window.addEventListener('focus', onFocus)
    return () => {
      alive.current = false
      window.clearInterval(timer.current)
      window.removeEventListener('focus', onFocus)
    }
  }, [refresh, intervalMs])

  return { data, error, refresh }
}
