import { ErrorMessage } from '../../components/ErrorMessage'
import { Spinner } from '../../components/Spinner'
import { CheckForm } from './CheckForm'
import styles from './CheckPage.module.css'
import { CheckResults } from './CheckResults'
import { useCheck } from './useCheck'

export function CheckPage() {
  const { result, loading, error, run } = useCheck()

  return (
    <section className={styles.page}>
      <div className={styles.intro}>
        <h2>Check a draft</h2>
        <p>
          Each sustainability claim is compared with approved SNHU reports. Verdicts are advice and
          can be wrong, so check the source before you publish.
        </p>
      </div>

      <CheckForm busy={loading} onCheck={run} />

      <div className={styles.results} aria-live="polite">
        {loading && <Spinner label="Checking, about 5 seconds per claim" />}
        {error && <ErrorMessage message={error} />}
        {result && <CheckResults result={result} />}
      </div>
    </section>
  )
}
