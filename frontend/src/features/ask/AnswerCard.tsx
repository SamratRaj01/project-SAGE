import type { Answer } from '../../api/types'
import { EvidenceItem } from '../../components/EvidenceItem'
import styles from './AnswerCard.module.css'

export function AnswerCard({ answer }: { answer: Answer }) {
  return (
    <article className={styles.card}>
      <p className={answer.found ? styles.text : styles.notFound}>{answer.text}</p>
      {answer.found && (
        <>
          <h3>Sources</h3>
          {answer.evidence.map((e) => (
            <EvidenceItem key={`${e.chunk_id}:${e.quote}`} evidence={e} />
          ))}
        </>
      )}
    </article>
  )
}
