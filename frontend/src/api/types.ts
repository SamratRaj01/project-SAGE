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
