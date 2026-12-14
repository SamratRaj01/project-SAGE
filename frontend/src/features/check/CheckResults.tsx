import type { CheckResult } from '../../api/types'
import { EmptyState } from '../../components/EmptyState'
import styles from './CheckPage.module.css'
import { ClaimCard } from './ClaimCard'
import { summarize } from './verdicts'

export function CheckResults({ result }: { result: CheckResult }) {
  const { claims, not_checked } = result
  return (
    <>
      {claims.length > 0 ? (
        <>
          <h3 className={styles.summary}>{summarize(claims)}</h3>
          <ol className={styles.list}>
            {claims.map((c) => (
              <li key={c.id}>
                <ClaimCard claim={c} />
              </li>
            ))}
          </ol>
        </>
      ) : (
        <EmptyState>No claims found that a report could confirm or contradict.</EmptyState>
      )}
      {not_checked.length > 0 && (
        <EmptyState>
          Not checked: {not_checked.map((n) => n.text).join(', ')}. Check these numbers yourself.
        </EmptyState>
      )}
    </>
  )
}
