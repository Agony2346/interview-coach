import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '@/lib/api'
import type { OpsState } from '@/lib/types'

/** Polls /api/ops and reports when the active operation finishes. */
export function useOperations(onSettled?: (ops: OpsState) => void) {
  const [ops, setOps] = useState<OpsState>({ current: null, last: null })
  const settledRef = useRef<string | null>(null)
  const callbackRef = useRef(onSettled)
  callbackRef.current = onSettled

  const refresh = useCallback(async () => {
    try {
      const value = await api.ops()
      setOps(value)
      if (!value.current && value.last && settledRef.current !== value.last.id) {
        settledRef.current = value.last.id
        callbackRef.current?.(value)
      }
      if (value.current) settledRef.current = null
    } catch {
      /* keep last snapshot on transient errors */
    }
  }, [])

  useEffect(() => {
    refresh()
    const timer = window.setInterval(refresh, 2000)
    const onFocus = () => refresh()
    window.addEventListener('focus', onFocus)
    return () => {
      window.clearInterval(timer)
      window.removeEventListener('focus', onFocus)
    }
  }, [refresh])

  return { ops, refresh }
}
