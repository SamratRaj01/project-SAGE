import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client'
import { getHealth, search } from '../../api/search'
import { SearchPage } from './SearchPage'

vi.mock('../../api/search')

const hit = { id: 'X_chunk_0', text: 'SNHU earned Gold', source: 'X', chunk_index: 0, score: 0.9 }

beforeEach(() => {
  vi.mocked(getHealth).mockResolvedValue({ status: 'ok', chunks: 372, sources: ['X'] })
  vi.mocked(search).mockReset()
})

async function ask(query: string) {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Question or keywords'), query)
  await user.click(screen.getByRole('button', { name: 'Search' }))
}

it('shows the library size', async () => {
  render(<SearchPage />)
  expect(await screen.findByText('372 passages from 1 report')).toBeInTheDocument()
})

it('tells the user to ingest when the library is empty', async () => {
  vi.mocked(getHealth).mockResolvedValue({ status: 'ok', chunks: 0, sources: [] })
  render(<SearchPage />)
  expect(await screen.findByText(/sustaincheck ingest/)).toBeInTheDocument()
})

it('shows an alert when the API is unreachable', async () => {
  vi.mocked(getHealth).mockRejectedValue(new ApiError(0, "Can't reach the SustainCheck API"))
  render(<SearchPage />)
  expect(await screen.findByRole('alert')).toHaveTextContent("Can't reach the SustainCheck API")
})

it('shows results after a search', async () => {
  vi.mocked(search).mockResolvedValue([hit])
  render(<SearchPage />)
  await ask('rating')
  expect(await screen.findByText('SNHU earned Gold')).toBeInTheDocument()
  expect(search).toHaveBeenCalledWith({ query: 'rating', k: 5 })
})

it('shows the search error', async () => {
  vi.mocked(search).mockRejectedValue(new ApiError(422, 'bad query'))
  render(<SearchPage />)
  await ask('rating')
  expect(await screen.findByRole('alert')).toHaveTextContent('bad query')
})

it('says so when nothing matches', async () => {
  vi.mocked(search).mockResolvedValue([])
  render(<SearchPage />)
  await ask('rating')
  expect(await screen.findByText(/No matching passages/)).toBeInTheDocument()
})
