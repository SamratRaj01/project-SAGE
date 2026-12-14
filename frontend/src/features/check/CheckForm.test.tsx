import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { CheckForm } from './CheckForm'

function setup(busy = false) {
  const onCheck = vi.fn()
  render(<CheckForm busy={busy} onCheck={onCheck} />)
  return { onCheck, user: userEvent.setup() }
}

it('submits the draft, line breaks included', async () => {
  const { onCheck, user } = setup()
  await user.type(screen.getByLabelText('Draft'), 'We earned Gold.{Enter}Really.')
  await user.click(screen.getByRole('button', { name: 'Check draft' }))
  expect(onCheck).toHaveBeenCalledExactlyOnceWith('We earned Gold.\nReally.')
})

it('is disabled for a blank draft', async () => {
  const { user } = setup()
  await user.type(screen.getByLabelText('Draft'), '   ')
  expect(screen.getByRole('button', { name: 'Check draft' })).toBeDisabled()
})

it('is disabled while a check runs', async () => {
  const { user } = setup(true)
  await user.type(screen.getByLabelText('Draft'), 'We earned Gold.')
  expect(screen.getByRole('button', { name: 'Check draft' })).toBeDisabled()
})

it('says where the draft is sent', () => {
  setup()
  expect(screen.getByText(/sent to Google Gemini/)).toBeInTheDocument()
})
