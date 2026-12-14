import { apiPost } from './client'
import type { CheckResult } from './types'

export function checkDraft(text: string): Promise<CheckResult> {
  return apiPost<CheckResult>('/check', { text })
}
