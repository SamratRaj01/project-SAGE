import type { SearchResult } from '../../api/types'
import { ResultCard } from './ResultCard'
import styles from './ResultList.module.css'

export function ResultList({ results }: { results: SearchResult[] }) {
  return (
    <ol className={styles.list}>
      {results.map((r) => (
        <li key={r.id}>
          <ResultCard result={r} />
        </li>
      ))}
    </ol>
  )
}
