import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiGet, apiPost } from './client'

function mockFetch(status: number, body: string) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(body, { status }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

async function caught(p: Promise<unknown>): Promise<ApiError> {
  try {
    await p
  } catch (e) {
    return e as ApiError
  }
  throw new Error('expected a rejection')
}

afterEach(() => vi.unstubAllGlobals())

describe('api client', () => {
  it('returns parsed JSON and prefixes /api', async () => {
    const fetchMock = mockFetch(200, '{"status":"ok"}')
    await expect(apiGet('/health')).resolves.toEqual({ status: 'ok' })
    expect(fetchMock.mock.calls[0][0]).toBe('/api/health')
  })

  it('uses a string detail as the message', async () => {
    mockFetch(422, '{"detail":"query is empty"}')
    const err = await caught(apiPost('/search', { query: '' }))
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(422)
    expect(err.message).toBe('query is empty')
  })

  it('uses the first msg of a FastAPI validation list', async () => {
    mockFetch(422, '{"detail":[{"msg":"String should have at least 1 character"}]}')
    const err = await caught(apiPost('/search', {}))
    expect(err.message).toBe('String should have at least 1 character')
  })

  it('maps a non-JSON 502 to a readable message', async () => {
    mockFetch(502, 'Bad Gateway')
    const err = await caught(apiGet('/health'))
    expect(err.status).toBe(502)
    expect(err.message).toBe("Can't reach the SustainCheck API")
  })

  it('shows the reason when the API itself answers with a 5xx', async () => {
    mockFetch(503, '{"detail":"No Gemini API key."}')
    const err = await caught(apiPost('/check', { text: 'x' }))
    expect(err.status).toBe(503)
    expect(err.message).toBe('No Gemini API key.')
  })

  it('maps a network failure to status 0', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const err = await caught(apiGet('/health'))
    expect(err.status).toBe(0)
    expect(err.message).toBe("Can't reach the SustainCheck API")
  })

  it('falls back to the status code', async () => {
    mockFetch(404, '{}')
    const err = await caught(apiGet('/nope'))
    expect(err.message).toBe('Request failed (404)')
  })
})
