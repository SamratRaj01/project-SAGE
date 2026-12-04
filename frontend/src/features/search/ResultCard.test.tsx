import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import type { SearchResult } from '../../api/types'
import { ResultCard } from './ResultCard'

const make = (text: string): SearchResult => ({
  id: 'SNHU_STARS_2026_chunk_4',
  text,
  source: 'SNHU_STARS_2026',
  chunk_index: 4,
  score: 0.8712,
})

it('shows report name and rounded score', () => {
  render(<ResultCard result={make('hello')} />)
  expect(screen.getByText('SNHU STARS 2026')).toBeInTheDocument()
  expect(screen.getByText('0.87')).toBeInTheDocument()
})

it('renders markup as literal text', () => {
  render(<ResultCard result={make('<b>x</b>')} />)
  expect(screen.getByText('<b>x</b>')).toBeInTheDocument()
})

it('collapses long passages until expanded', async () => {
  const long = 'a'.repeat(700)
  render(<ResultCard result={make(long)} />)
  expect(screen.queryByText(long)).not.toBeInTheDocument()
  await userEvent.setup().click(screen.getByRole('button', { name: 'Show more' }))
  expect(screen.getByText(long)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Show less' })).toBeInTheDocument()
})

it('has no toggle for short passages', () => {
  render(<ResultCard result={make('short')} />)
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})
