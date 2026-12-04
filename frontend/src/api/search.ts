import { apiGet, apiPost } from './client'
import type { HealthResponse, SearchRequest, SearchResult } from './types'

export function search(req: SearchRequest): Promise<SearchResult[]> {
  return apiPost<SearchResult[]>('/search', req)
}

export function getHealth(): Promise<HealthResponse> {
  return apiGet<HealthResponse>('/health')
}
