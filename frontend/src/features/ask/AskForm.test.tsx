import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { AskForm } from './AskForm'

it('asks only once there is a question', async () => {
  const onAsk = vi.fn()
  render(<AskForm busy={false} onAsk={onAsk} />)
  const button = screen.getByRole('button', { name: 'Ask' })
  expect(button).toBeDisabled()
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Question'), '   ')
  expect(button).toBeDisabled()
  await user.type(screen.getByLabelText('Question'), 'What is the score?  ')
  await user.click(button)
  expect(onAsk).toHaveBeenCalledWith('What is the score?')
})

it('waits while a question is being answered', () => {
  render(<AskForm busy onAsk={vi.fn()} />)
  expect(screen.getByRole('button', { name: 'Ask' })).toBeDisabled()
})

it('limits a question to 1,000 characters', () => {
  render(<AskForm busy={false} onAsk={vi.fn()} />)
  expect(screen.getByLabelText('Question')).toHaveAttribute('maxLength', '1000')
})
