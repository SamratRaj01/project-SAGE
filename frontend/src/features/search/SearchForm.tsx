import { useState, type FormEvent } from 'react'
import type { SearchRequest } from '../../api/types'
import { formatSource } from './formatSource'
import styles from './SearchForm.module.css'

const K_OPTIONS = [3, 5, 10, 20]

interface Props {
  sources: string[]
  busy: boolean
  onSearch: (req: SearchRequest) => void
}

export function SearchForm({ sources, busy, onSearch }: Props) {
  const [query, setQuery] = useState('')
  const [k, setK] = useState(5)
  const [source, setSource] = useState('')
  const trimmed = query.trim()
  const canSubmit = trimmed !== '' && !busy

  function submit(e: FormEvent) {
    e.preventDefault()
    if (!canSubmit) return
    onSearch(source ? { query: trimmed, k, source } : { query: trimmed, k })
  }

  return (
    <form className={styles.form} onSubmit={submit}>
      <label className={styles.query}>
        <span>Question or keywords</span>
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="What STARS rating did SNHU receive?"
          autoFocus
        />
      </label>
      <div className={styles.row}>
        <label>
          <span>Report</span>
          <select value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">All reports</option>
            {sources.map((s) => (
              <option key={s} value={s}>
                {formatSource(s)}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>Results</span>
          <select value={k} onChange={(e) => setK(Number(e.target.value))}>
            {K_OPTIONS.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={!canSubmit}>
          Search
        </button>
      </div>
    </form>
  )
}
