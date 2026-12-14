import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { getHealth } from './api/search'
import App from './App'

vi.mock('./api/search')

it('opens on the draft check and keeps the draft when switching screens', async () => {
  vi.mocked(getHealth).mockResolvedValue({ status: 'ok', chunks: 1, sources: ['X'] })
  render(<App />)
  const user = userEvent.setup()
  const draft = screen.getByLabelText('Draft')
  expect(draft).toBeVisible()
  expect(screen.getByRole('button', { name: 'Check a draft' })).toHaveAttribute('aria-current', 'page')
  await user.type(draft, 'We earned Gold')

  await user.click(screen.getByRole('button', { name: 'Search reports' }))
  expect(screen.getByLabelText('Question or keywords')).toBeVisible()
  expect(draft).not.toBeVisible()

  await user.click(screen.getByRole('button', { name: 'Check a draft' }))
  expect(screen.getByLabelText('Draft')).toHaveValue('We earned Gold')
})
