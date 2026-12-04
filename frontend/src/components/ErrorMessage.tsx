import styles from './Notice.module.css'

export function ErrorMessage({ message }: { message: string }) {
  return (
    <p role="alert" className={`${styles.notice} ${styles.error}`}>
      {message}
    </p>
  )
}
