import { useEffect, useState } from 'react'
import { errorMessage } from '../../api/errors'
import { getHealth } from '../../api/search'
import type { HealthResponse } from '../../api/types'

export function useLibraryInfo() {
  const [info, setInfo] = useState<HealthResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getHealth()
      .then((h) => active && setInfo(h))
      .catch((e: unknown) => active && setError(errorMessage(e)))
    return () => {
      active = false
    }
  }, [])

  return { info, error }
}
