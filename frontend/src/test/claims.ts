import type { CheckResult, Claim, ClaimVerdict } from '../api/types'

export const noSource: ClaimVerdict = {
  verdict: 'no_source_found',
  reason: null,
  explanation: '',
  evidence: [],
  rewrite: null,
}

export const needsAFix: ClaimVerdict = {
  verdict: 'needs_a_fix',
  reason: 'rounded_up',
  explanation: 'The report gives 82.76%.',
  evidence: [
    {
      chunk_id: 'SNHU_STARS_2026_chunk_18',
      source: 'SNHU_STARS_2026',
      report_title: 'STARS Report',
      report_date: '2026-02-26',
      pages: [19, 20],
      quote: 'Percentage of departments: 82.76',
      passage: 'Academic departments with sustainability research\nPercentage of departments: 82.76',
    },
  ],
  rewrite: 'About 83% of our departments',
}

export const holdsUp: ClaimVerdict = {
  ...needsAFix,
  verdict: 'holds_up',
  reason: null,
  rewrite: null,
}

export function makeClaim(id: string, result: ClaimVerdict | null): Claim {
  const quote = `quote ${id}`
  return { id, text: `SNHU ${quote}`, quote, start: 0, end: quote.length, type: 'number', result }
}

export function makeResult(claims: Claim[], notChecked: string[] = []): CheckResult {
  return {
    schema_version: '1.0',
    draft_hash: 'h',
    model: 'm',
    checked_at: '2026-12-10T00:00:00Z',
    claims,
    not_checked: notChecked.map((text) => ({ text, start: 0, end: text.length })),
  }
}
