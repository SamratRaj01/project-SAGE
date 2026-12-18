import { useState, type FormEvent } from 'react'
import styles from './AskForm.module.css'

interface Props {
  busy: boolean
  onAsk: (question: string) => void
}

export function AskForm({ busy, onAsk }: Props) {
  const [question, setQuestion] = useState('')
  const canSubmit = question.trim() !== '' && !busy

  function submit(e: FormEvent) {
    e.preventDefault()
    if (canSubmit) onAsk(question.trim())
  }

  return (
    <form className={styles.form} onSubmit={submit}>
      <label>
        <span>Question</span>
        <input
          type="text"
          value={question}
          maxLength={1000}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="How much electricity did SNHU use?"
          autoFocus
        />
      </label>
      <div className={styles.row}>
        <p>The question is sent to Google Gemini with passages from the reports.</p>
        <button type="submit" disabled={!canSubmit}>
          Ask
        </button>
      </div>
    </form>
  )
}
