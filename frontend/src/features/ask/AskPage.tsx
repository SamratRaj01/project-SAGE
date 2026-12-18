import { ErrorMessage } from '../../components/ErrorMessage'
import { Spinner } from '../../components/Spinner'
import { AnswerCard } from './AnswerCard'
import { AskForm } from './AskForm'
import styles from './AskPage.module.css'
import { useAsk } from './useAsk'

export function AskPage() {
  const { result, loading, error, run } = useAsk()

  return (
    <section className={styles.page}>
      <div className={styles.intro}>
        <h2>Ask the reports</h2>
        <p>
          Answers come only from approved SNHU reports, with the report&apos;s own words as the
          source. Check the source before you use a figure.
        </p>
      </div>

      <AskForm busy={loading} onAsk={run} />

      <div className={styles.results} aria-live="polite">
        {loading && <Spinner label="Looking it up, about 5 seconds" />}
        {error && <ErrorMessage message={error} />}
        {result && <AnswerCard answer={result} />}
      </div>
    </section>
  )
}
