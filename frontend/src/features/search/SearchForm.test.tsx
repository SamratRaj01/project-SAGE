import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { SearchForm } from './SearchForm'

const sources = ['SNHU_STARS_2026', 'OTHER']

function setup(busy = false) {
  const onSearch = vi.fn()
  render(<SearchForm sources={sources} busy={busy} onSearch={onSearch} />)
  return { onSearch, user: userEvent.setup() }
}

it('disables search for empty or blank queries', async () => {
  const { user } = setup()
  const button = screen.getByRole('button', { name: 'Search' })
  expect(button).toBeDisabled()
  await user.type(screen.getByLabelText('Question or keywords'), '   ')
  expect(button).toBeDisabled()
})

it('submits a trimmed query with k and report', async () => {
  const { onSearch, user } = setup()
  await user.type(screen.getByLabelText('Question or keywords'), '  rating ')
  await user.selectOptions(screen.getByLabelText('Results'), '3')
  await user.selectOptions(screen.getByLabelText('Report'), 'SNHU_STARS_2026')
  await user.click(screen.getByRole('button', { name: 'Search' }))
  expect(onSearch).toHaveBeenCalledWith({ query: 'rating', k: 3, source: 'SNHU_STARS_2026' })
})

it('omits source for all reports and defaults k to 5', async () => {
  const { onSearch, user } = setup()
  await user.type(screen.getByLabelText('Question or keywords'), 'rating{Enter}')
  expect(onSearch).toHaveBeenCalledWith({ query: 'rating', k: 5 })
})

it('is disabled while busy', async () => {
  const { user } = setup(true)
  await user.type(screen.getByLabelText('Question or keywords'), 'rating')
  expect(screen.getByRole('button', { name: 'Search' })).toBeDisabled()
})
