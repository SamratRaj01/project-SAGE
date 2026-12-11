import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { holdsUp, makeClaim, needsAFix, noSource } from '../../test/claims'
import { ClaimCard } from './ClaimCard'

it('shows what to change and where the evidence is', () => {
  render(<ClaimCard claim={makeClaim('c1', needsAFix)} />)
  expect(screen.getByText('Needs a fix')).toBeInTheDocument()
  expect(screen.getByText('Rounded up')).toBeInTheDocument()
  expect(screen.getByText('quote c1')).toBeInTheDocument()
  expect(screen.getByText('The report gives 82.76%.')).toBeInTheDocument()
  expect(screen.getByText('About 83% of our departments')).toBeInTheDocument()
  expect(screen.getByText('Percentage of departments: 82.76')).toBeInTheDocument()
  expect(screen.getByText('STARS Report, Feb 26, 2026, pages 19, 20')).toBeInTheDocument()
})

it('says so when a fix has no suggested wording', () => {
  render(<ClaimCard claim={makeClaim('c1', { ...needsAFix, rewrite: null })} />)
  expect(screen.getByText(/No suggested wording/)).toBeInTheDocument()
})

it('shows the source but no suggestion when a claim holds up', () => {
  render(<ClaimCard claim={makeClaim('c1', holdsUp)} />)
  expect(screen.getByText('Holds up')).toBeInTheDocument()
  expect(screen.getByText(/STARS Report/)).toBeInTheDocument()
  expect(screen.queryByText(/suggested wording/i)).not.toBeInTheDocument()
})

it('shows only the verdict when no source is found', () => {
  render(<ClaimCard claim={makeClaim('c1', noSource)} />)
  expect(screen.getByRole('article')).toHaveTextContent(/^No source foundquote c1$/)
})
