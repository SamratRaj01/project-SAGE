import { useState } from 'react'
import type { SearchResult } from '../../api/types'
import { formatSource } from './formatSource'
import styles from './ResultCard.module.css'

const PREVIEW_CHARS = 600

export function ResultCard({ result }: { result: SearchResult }) {
  const [expanded, setExpanded] = useState(false)
  const long = result.text.length > PREVIEW_CHARS
  const shown = long && !expanded ? `${result.text.slice(0, PREVIEW_CHARS).trimEnd()}…` : result.text
  const reranked = result.rerank_score != null
  const score = result.rerank_score ?? result.score
  // reranker scores of weak matches are often below 0.005; "0.00" would read as zero
  const shownScore = score > 0 && score < 0.005 ? '<0.01' : score.toFixed(2)

  return (
    <article className={styles.card}>
      <header className={styles.meta}>
        <span className={styles.source}>{formatSource(result.source)}</span>
        <span
          className={styles.score}
          title={
            reranked
              ? 'Relevance to your query, from the reranker (higher is better)'
              : 'Similarity to your query (higher is closer)'
          }
        >
          {shownScore}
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
