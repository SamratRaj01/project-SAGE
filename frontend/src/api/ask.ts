import { apiPost } from './client'
import type { Answer } from './types'

export function askQuestion(question: string): Promise<Answer> {
  return apiPost<Answer>('/ask', { question })
}
