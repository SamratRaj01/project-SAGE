const BASE = '/api'
const UNREACHABLE = "Can't reach the SustainCheck API"

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function detailMessage(body: unknown): string | null {
  if (typeof body !== 'object' || body === null || !('detail' in body)) return null
  const { detail } = body
  if (typeof detail === 'string') return detail
  // FastAPI validation errors: [{loc, msg, type}, ...]
  if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') return detail[0].msg
  return null
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, init)
  } catch {
    throw new ApiError(0, UNREACHABLE)
  }
  // the dev proxy answers 5xx with a non-JSON body while the backend is down or starting
  const body: unknown = await res.json().catch(() => null)
  if (res.ok) return body as T
  if (res.status >= 500) throw new ApiError(res.status, UNREACHABLE)
  throw new ApiError(res.status, detailMessage(body) ?? `Request failed (${res.status})`)
}

export function apiGet<T>(path: string): Promise<T> {
  return request<T>(path)
}

export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  })
}
