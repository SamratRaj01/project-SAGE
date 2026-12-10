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

it('shows the reranker score when present', () => {
  render(<ResultCard result={{ ...make('hello'), rerank_score: 0.934 }} />)
  const score = screen.getByText('0.93')
  expect(score).toHaveAttribute(
    'title',
    'Relevance to your query, from the reranker (higher is better)',
  )
  expect(screen.queryByText('0.87')).not.toBeInTheDocument()
})

it('shows similarity when not reranked', () => {
  render(<ResultCard result={{ ...make('hello'), rerank_score: null }} />)
  expect(screen.getByText('0.87')).toHaveAttribute(
    'title',
    'Similarity to your query (higher is closer)',
  )
})

it('shows tiny reranker scores as under 0.01, not 0.00', () => {
  render(<ResultCard result={{ ...make('hello'), rerank_score: 0.0031 }} />)
  expect(screen.getByText('<0.01')).toBeInTheDocument()
})
