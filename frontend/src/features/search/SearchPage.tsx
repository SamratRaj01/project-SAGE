import { EmptyState } from '../../components/EmptyState'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Spinner } from '../../components/Spinner'
import { ResultList } from './ResultList'
import { SearchForm } from './SearchForm'
import styles from './SearchPage.module.css'
import { useLibraryInfo } from './useLibraryInfo'
import { useSearch } from './useSearch'

function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? '' : 's'}`
}

export function SearchPage() {
  const library = useLibraryInfo()
  const { results, loading, error, searched, run } = useSearch()

  return (
    <section className={styles.page}>
      <div className={styles.intro}>
        <h2>Search the report library</h2>
        <p>Find the passages in approved SNHU reports that match a question or claim.</p>
        {library.info && library.info.chunks > 0 && (
          <p className={styles.status}>
            {plural(library.info.chunks, 'passage')} from {plural(library.info.sources.length, 'report')}
          </p>
        )}
      </div>

      {library.error && <ErrorMessage message={library.error} />}
      {library.info?.chunks === 0 && (
        <EmptyState>
          The library is empty. Add reports with <code>sustaincheck ingest</code>.
        </EmptyState>
      )}

      <SearchForm sources={library.info?.sources ?? []} busy={loading} onSearch={run} />

      <div className={styles.results} aria-live="polite">
        {loading && <Spinner />}
        {!loading && error && <ErrorMessage message={error} />}
        {!loading && !error && searched && results.length === 0 && (
          <EmptyState>No matching passages. Try other words or another report.</EmptyState>
        )}
        {!loading && !error && results.length > 0 && <ResultList results={results} />}
      </div>
    </section>
  )
}
