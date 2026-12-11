import type { Claim, FixReason, Verdict } from '../../api/types'

export const VERDICT_LABELS: Record<Verdict, string> = {
  holds_up: 'Holds up',
  needs_a_fix: 'Needs a fix',
  no_source_found: 'No source found',
}

export const REASON_LABELS: Record<FixReason, string> = {
  outdated: 'Outdated',
  rounded_up: 'Rounded up',
  overstated: 'Overstated',
  incorrect: 'Incorrect',
}

export function summarize(claims: Claim[]): string {
  const count = (v: Verdict) => claims.filter((c) => c.result?.verdict === v).length
  const fix = count('needs_a_fix')
  const none = count('no_source_found')
  const ok = count('holds_up')
  const parts = [
    fix && `${fix} ${fix === 1 ? 'needs' : 'need'} a fix`,
    none && `${none} no source found`,
    ok && `${ok} ${ok === 1 ? 'holds' : 'hold'} up`,
  ].filter(Boolean)
  return `${claims.length} ${claims.length === 1 ? 'claim' : 'claims'}: ${parts.join(', ')}`
}
