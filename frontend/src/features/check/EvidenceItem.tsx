import type { Evidence } from '../../api/types'
import styles from './ClaimCard.module.css'

function formatDate(iso: string): string {
  // a bare date parses as UTC, which is the day before in New Hampshire
  return new Date(`${iso}T00:00:00`).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

export function EvidenceItem({ evidence }: { evidence: Evidence }) {
  const { pages } = evidence
  const where = pages.length ? `, ${pages.length === 1 ? 'page' : 'pages'} ${pages.join(', ')}` : ''
  return (
    <figure className={styles.evidence}>
      <figcaption>
        {`${evidence.report_title}, ${formatDate(evidence.report_date)}${where}`}
      </figcaption>
      <q>{evidence.quote}</q>
    </figure>
  )
}
