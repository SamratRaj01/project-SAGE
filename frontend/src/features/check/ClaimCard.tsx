import type { Claim } from '../../api/types'
import styles from './ClaimCard.module.css'
import { EvidenceItem } from '../../components/EvidenceItem'
import { REASON_LABELS, VERDICT_LABELS } from './verdicts'

export function ClaimCard({ claim }: { claim: Claim }) {
  const { result } = claim
  return (
    <article className={styles.card}>
      {result && (
        <header className={styles.meta}>
          <span className={`${styles.badge} ${styles[result.verdict]}`}>
            {VERDICT_LABELS[result.verdict]}
          </span>
          {result.reason && <span className={styles.reason}>{REASON_LABELS[result.reason]}</span>}
        </header>
      )}
      <blockquote className={styles.quote}>{claim.quote}</blockquote>
      {result?.explanation && <p className={styles.explanation}>{result.explanation}</p>}
      {result?.verdict === 'needs_a_fix' &&
        (result.rewrite ? (
          <div className={styles.rewrite}>
            <span>Suggested wording</span>
            <p>{result.rewrite}</p>
          </div>
        ) : (
          <p className={styles.explanation}>
            No suggested wording could be verified. Use the source below.
          </p>
        ))}
      {result?.evidence.map((e) => (
        <EvidenceItem key={`${e.chunk_id}:${e.quote}`} evidence={e} />
      ))}
    </article>
  )
}
