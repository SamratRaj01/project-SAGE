import { useState } from 'react'
import type { Evidence } from '../api/types'
import styles from './EvidenceItem.module.css'

function formatDate(iso: string): string {
  // a bare date parses as UTC, which is the day before in New Hampshire
  return new Date(`${iso}T00:00:00`).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

function Passage({ text, quote }: { text: string; quote: string }) {
  const at = text.indexOf(quote)
  return (
    <div className={styles.passage}>
      {at < 0 ? (
        text
      ) : (
        <>
          {text.slice(0, at)}
          <mark>{quote}</mark>
          {text.slice(at + quote.length)}
        </>
      )}
    </div>
  )
}

export function EvidenceItem({ evidence }: { evidence: Evidence }) {
  const [open, setOpen] = useState(false)
  const { pages } = evidence
  const where = pages.length ? `, ${pages.length === 1 ? 'page' : 'pages'} ${pages.join(', ')}` : ''
  return (
    <figure className={styles.evidence}>
      <figcaption>
        <button
          type="button"
          className={styles.toggle}
          aria-expanded={open}
          title={open ? 'Hide the passage' : 'Show the whole passage'}
          onClick={() => setOpen(!open)}
        >
          {`${evidence.report_title}, ${formatDate(evidence.report_date)}${where}`}
        </button>
      </figcaption>
      <q>{evidence.quote}</q>
      {open && <Passage text={evidence.passage} quote={evidence.quote} />}
    </figure>
  )
}
