// Mirrors src/sustaincheck/schemas.py
export interface SearchResult {
  id: string
  text: string
  source: string
  chunk_index: number
  score: number
  header?: string | null
  rerank_score?: number | null
  report_title?: string | null
  report_date?: string | null
  pages?: number[]
}

export interface SearchRequest {
  query: string
  k?: number
  source?: string
}

export interface HealthResponse {
  status: string
  chunks: number
  sources: string[]
}

export type Verdict = 'holds_up' | 'needs_a_fix' | 'no_source_found'
export type FixReason = 'outdated' | 'rounded_up' | 'overstated' | 'incorrect'

export interface Evidence {
  chunk_id: string
  source: string
  report_title: string
  report_date: string
  pages: number[]
  quote: string
  passage: string
}

export interface ClaimVerdict {
  verdict: Verdict
  reason: FixReason | null
  explanation: string
  evidence: Evidence[]
  rewrite: string | null
}

export interface TextSpan {
  text: string
  start: number
  end: number
}

export interface Claim {
  id: string
  text: string
  quote: string
  start: number
  end: number
  type: 'number' | 'date' | 'rating' | 'achievement'
  result: ClaimVerdict | null
}

export interface CheckResult {
  schema_version: string
  draft_hash: string
  model: string
  checked_at: string
  claims: Claim[]
  not_checked: TextSpan[]
}

export interface Answer {
  schema_version: string
  question: string
  model: string
  answered_at: string
  found: boolean
  text: string
  evidence: Evidence[]
}
