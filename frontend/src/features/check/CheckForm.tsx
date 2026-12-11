import { useState, type FormEvent } from 'react'
import styles from './CheckForm.module.css'

interface Props {
  busy: boolean
  onCheck: (text: string) => void
}

export function CheckForm({ busy, onCheck }: Props) {
  const [text, setText] = useState('')
  const canSubmit = text.trim() !== '' && !busy

  function submit(e: FormEvent) {
    e.preventDefault()
    if (canSubmit) onCheck(text)
  }

  return (
    <form className={styles.form} onSubmit={submit}>
      <label>
        <span>Draft</span>
        <textarea
          rows={8}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste a post, page or paragraph"
          autoFocus
        />
      </label>
      <div className={styles.row}>
        <p>
          The draft is sent to Google Gemini. Paste only published or approved text, nothing
          confidential.
        </p>
        <button type="submit" disabled={!canSubmit}>
          Check draft
        </button>
      </div>
    </form>
  )
}
