import styles from './App.module.css'
import { SearchPage } from './features/search/SearchPage'

export default function App() {
  return (
    <div className={styles.shell}>
      <header className={styles.header}>
        <h1>SustainCheck</h1>
        <span>Sustainability claims, checked against SNHU reports</span>
      </header>
      <main>
        <SearchPage />
      </main>
    </div>
  )
}
