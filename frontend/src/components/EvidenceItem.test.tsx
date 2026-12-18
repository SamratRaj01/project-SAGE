import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import type { Evidence } from '../api/types'
import { EvidenceItem } from './EvidenceItem'

const evidence: Evidence = {
  chunk_id: 'SNHU_STARS_2026_chunk_40',
  source: 'SNHU_STARS_2026',
  report_title: 'STARS Report',
  report_date: '2026-02-26',
  pages: [88],
  quote: 'Total electricity consumption: 12,886.625',
  passage: 'OP-5 Building Energy\nTotal electricity consumption: 12,886.625\nTotal fuel: 3,100',
}

const caption = () => screen.getByRole('button', { name: 'STARS Report, Feb 26, 2026, page 88' })

it('keeps the passage closed until the source is clicked', () => {
  render(<EvidenceItem evidence={evidence} />)
  expect(caption()).toHaveAttribute('aria-expanded', 'false')
  expect(screen.queryByText(/OP-5 Building Energy/)).not.toBeInTheDocument()
})

it('opens the passage with the quote highlighted, and closes it again', async () => {
  render(<EvidenceItem evidence={evidence} />)
  await userEvent.click(caption())
  expect(caption()).toHaveAttribute('aria-expanded', 'true')
  expect(screen.getByText(/OP-5 Building Energy/)).toBeInTheDocument()
  expect(screen.getByText(/Total fuel: 3,100/)).toBeInTheDocument()
  expect(document.querySelector('mark')).toHaveTextContent(evidence.quote)

  await userEvent.click(caption())
  expect(screen.queryByText(/OP-5 Building Energy/)).not.toBeInTheDocument()
})

it('shows the passage unmarked when the quote is not in it', async () => {
  render(<EvidenceItem evidence={{ ...evidence, quote: 'not in the passage' }} />)
  await userEvent.click(caption())
  expect(screen.getByText(/OP-5 Building Energy/)).toBeInTheDocument()
  expect(document.querySelector('mark')).toBeNull()
})
