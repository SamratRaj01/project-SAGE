import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { found, notFound } from '../../test/answers'
import { AnswerCard } from './AnswerCard'

it('shows the answer and each source', () => {
  render(<AnswerCard answer={found} />)
  expect(screen.getByText('SNHU used about 12,900 MWh of electricity.')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Sources' })).toBeInTheDocument()
  expect(screen.getAllByRole('figure')).toHaveLength(1)
  expect(screen.getByText('Total electricity consumption: 12,886.625')).toBeInTheDocument()
})

it('shows no sources when the reports do not say', () => {
  render(<AnswerCard answer={notFound} />)
  expect(screen.getByText("The reports don't say.")).toBeInTheDocument()
  expect(screen.queryByRole('heading', { name: 'Sources' })).toBeNull()
  expect(screen.queryAllByRole('figure')).toHaveLength(0)
})
