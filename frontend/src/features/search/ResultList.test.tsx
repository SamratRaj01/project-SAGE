import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import type { SearchResult } from '../../api/types'
import { ResultList } from './ResultList'

const hit = (id: string, text: string): SearchResult => ({
  id,
  text,
  source: 'X',
  chunk_index: 0,
  score: 0.5,
})

it('renders one card per result in order', () => {
  render(<ResultList results={[hit('a', 'first'), hit('b', 'second')]} />)
  const items = screen.getAllByRole('listitem')
  expect(items).toHaveLength(2)
  expect(items[0]).toHaveTextContent('first')
  expect(items[1]).toHaveTextContent('second')
})
