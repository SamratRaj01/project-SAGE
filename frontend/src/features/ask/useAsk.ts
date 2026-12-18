import { useCallback, useRef, useState } from 'react'
import { askQuestion } from '../../api/ask'
import { errorMessage } from '../../api/errors'
import type { Answer } from '../../api/types'

export function useAsk() {
  const [result, setResult] = useState<Answer | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // a ref, so a double click can't start (and pay for) a second answer before the next render
  const running = useRef(false)

  const run = useCallback((question: string) => {
    if (running.current) return
    running.current = true
    setLoading(true)
    setError(null)
    setResult(null)
    askQuestion(question)
      .then(setResult)
      .catch((e: unknown) => setError(errorMessage(e)))
      .finally(() => {
        running.current = false
        setLoading(false)
      })
  }, [])

  return { result, loading, error, run }
}
