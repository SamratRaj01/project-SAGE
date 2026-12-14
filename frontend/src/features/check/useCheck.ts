import { useCallback, useRef, useState } from 'react'
import { checkDraft } from '../../api/check'
import { errorMessage } from '../../api/errors'
import type { CheckResult } from '../../api/types'

export function useCheck() {
  const [result, setResult] = useState<CheckResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // a ref, so a double click can't start (and pay for) a second check before the next render
  const running = useRef(false)

  const run = useCallback((text: string) => {
    if (running.current) return
    running.current = true
    setLoading(true)
    setError(null)
    setResult(null)
    checkDraft(text)
      .then(setResult)
      .catch((e: unknown) => setError(errorMessage(e)))
      .finally(() => {
        running.current = false
        setLoading(false)
      })
  }, [])

  return { result, loading, error, run }
}
