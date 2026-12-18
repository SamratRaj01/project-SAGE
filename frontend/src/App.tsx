import { useState } from 'react'
import styles from './App.module.css'
import { AskPage } from './features/ask/AskPage'
import { CheckPage } from './features/check/CheckPage'
import { SearchPage } from './features/search/SearchPage'

const SCREENS = [
  { id: 'check', label: 'Check a draft', Page: CheckPage },
  { id: 'search', label: 'Search reports', Page: SearchPage },
  { id: 'ask', label: 'Ask the reports', Page: AskPage },
]

export default function App() {
  const [current, setCurrent] = useState('check')

  return (
    <div className={styles.shell}>
      <header className={styles.header}>
        <h1>SustainCheck</h1>
        <span>Sustainability claims, checked against SNHU reports</span>
        <nav className={styles.nav}>
          {SCREENS.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              aria-current={id === current ? 'page' : undefined}
              onClick={() => setCurrent(id)}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>
      <main>
        {/* hidden, not unmounted: switching screens must not lose a draft or a running check */}
        {SCREENS.map(({ id, Page }) => (
          <div key={id} hidden={id !== current}>
            <Page />
          </div>
        ))}
      </main>
    </div>
  )
}
