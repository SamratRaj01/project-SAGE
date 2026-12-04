import { useState } from 'react'
import type { SearchResult } from '../../api/types'
import { formatSource } from './formatSource'
import styles from './ResultCard.module.css'

const PREVIEW_CHARS = 600

export function ResultCard({ result }: { result: SearchResult }) {
  const [expanded, setExpanded] = useState(false)
  const long = result.text.length > PREVIEW_CHARS
  const shown = long && !expanded ? `${result.text.slice(0, PREVIEW_CHARS).trimEnd()}…` : result.text

  return (
    <article className={styles.card}>
      <header className={styles.meta}>
        <span className={styles.source}>{formatSource(result.source)}</span>
        <span className={styles.score} title="Similarity to your query (higher is closer)">
          {result.score.toFixed(2)}
        </span>
      </header>
      <p className={styles.text}>{shown}</p>
      {long && (
        <button type="button" className={styles.toggle} onClick={() => setExpanded(!expanded)}>
          {expanded ? 'Show less' : 'Show more'}
        </button>
      )}
    </article>
  )
}
