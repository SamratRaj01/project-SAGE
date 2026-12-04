import { afterEach, expect, it, vi } from 'vitest'
import { getHealth, search } from './search'

afterEach(() => vi.unstubAllGlobals())

it('search POSTs the request as JSON', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response('[]', { status: 200 }))
  vi.stubGlobal('fetch', fetchMock)
  await expect(search({ query: 'q', k: 3 })).resolves.toEqual([])
  const [url, init] = fetchMock.mock.calls[0]
  expect(url).toBe('/api/search')
  expect(init.method).toBe('POST')
  expect(init.headers).toEqual({ 'content-type': 'application/json' })
  expect(init.body).toBe('{"query":"q","k":3}')
})

it('getHealth GETs /api/health', async () => {
  const body = '{"status":"ok","chunks":1,"sources":["X"]}'
  const fetchMock = vi.fn().mockResolvedValue(new Response(body, { status: 200 }))
  vi.stubGlobal('fetch', fetchMock)
  await expect(getHealth()).resolves.toEqual({ status: 'ok', chunks: 1, sources: ['X'] })
  expect(fetchMock.mock.calls[0][0]).toBe('/api/health')
})
