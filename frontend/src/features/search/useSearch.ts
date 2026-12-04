import { useCallback, useRef, useState } from 'react'
import { errorMessage } from '../../api/errors'
import { search } from '../../api/search'
import type { SearchRequest, SearchResult } from '../../api/types'

export function useSearch() {
  const [results, setResults] = useState<SearchResult[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [searched, setSearched] = useState(false)
  // only the latest request may update state; older responses are dropped
  const latest = useRef(0)

  const run = useCallback((req: SearchRequest) => {
    const id = ++latest.current
    setLoading(true)
    setError(null)
    search(req)
      .then((hits) => {
        if (id === latest.current) setResults(hits)
      })
      .catch((e: unknown) => {
        if (id !== latest.current) return
        setResults([])
        setError(errorMessage(e))
      })
      .finally(() => {
        if (id !== latest.current) return
        setLoading(false)
        setSearched(true)
      })
  }, [])

  return { results, loading, error, searched, run }
}
