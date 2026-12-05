// Mirrors src/sustaincheck/schemas.py
export interface SearchResult {
  id: string
  text: string
  source: string
  chunk_index: number
  score: number
  header?: string | null
  rerank_score?: number | null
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
