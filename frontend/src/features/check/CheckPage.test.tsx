import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import { checkDraft } from '../../api/check'
import { ApiError } from '../../api/client'
import { holdsUp, makeClaim, makeResult, needsAFix, noSource } from '../../test/claims'
import { CheckPage } from './CheckPage'

vi.mock('../../api/check')

beforeEach(() => {
  vi.mocked(checkDraft).mockReset()
})

async function submit() {
  render(<CheckPage />)
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Draft'), 'a draft')
  await user.click(screen.getByRole('button', { name: 'Check draft' }))
}

it('lists every claim in draft order under a summary', async () => {
  const claims = [makeClaim('c1', needsAFix), makeClaim('c2', holdsUp), makeClaim('c3', noSource)]
  vi.mocked(checkDraft).mockResolvedValue(makeResult(claims))
  await submit()
  expect(
    await screen.findByText('3 claims: 1 needs a fix, 1 no source found, 1 holds up'),
  ).toBeInTheDocument()
  const items = screen.getAllByRole('listitem')
  expect(items.map((i) => i.querySelector('blockquote')?.textContent)).toEqual([
    'quote c1',
    'quote c2',
    'quote c3',
  ])
})

it('warns about numbers nobody checked', async () => {
  vi.mocked(checkDraft).mockResolvedValue(makeResult([makeClaim('c1', holdsUp)], ['1,200', '45%']))
  await submit()
  expect(await screen.findByText(/Not checked: 1,200, 45%/)).toBeInTheDocument()
})

it('says so when there is nothing to check', async () => {
  vi.mocked(checkDraft).mockResolvedValue(makeResult([]))
  await submit()
  expect(await screen.findByText(/No claims found/)).toBeInTheDocument()
})

it('shows progress while checking', async () => {
  vi.mocked(checkDraft).mockReturnValue(new Promise(() => {}))
  await submit()
  expect(screen.getByRole('status')).toHaveTextContent(/Checking/)
})

it('shows the error', async () => {
  vi.mocked(checkDraft).mockRejectedValue(new ApiError(503, 'No Gemini API key.'))
  await submit()
  expect(await screen.findByRole('alert')).toHaveTextContent('No Gemini API key.')
})
