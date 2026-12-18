import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import { askQuestion } from '../../api/ask'
import { ApiError } from '../../api/client'
import { found } from '../../test/answers'
import { AskPage } from './AskPage'

vi.mock('../../api/ask')

beforeEach(() => {
  vi.mocked(askQuestion).mockReset()
})

async function ask() {
  render(<AskPage />)
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Question'), 'How much electricity?')
  await user.click(screen.getByRole('button', { name: 'Ask' }))
}

it('shows the answer to the question asked', async () => {
  vi.mocked(askQuestion).mockResolvedValue(found)
  await ask()
  expect(askQuestion).toHaveBeenCalledWith('How much electricity?')
  expect(await screen.findByText(found.text)).toBeInTheDocument()
})

it('shows the error', async () => {
  vi.mocked(askQuestion).mockRejectedValue(new ApiError(503, 'No Gemini API key.'))
  await ask()
  expect(await screen.findByText('No Gemini API key.')).toBeInTheDocument()
})
