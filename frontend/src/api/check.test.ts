import { afterEach, expect, it, vi } from 'vitest'
import { checkDraft } from './check'

afterEach(() => vi.unstubAllGlobals())

it('POSTs the draft as JSON', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response('{"claims":[]}', { status: 200 }))
  vi.stubGlobal('fetch', fetchMock)
  await expect(checkDraft('We earned Gold')).resolves.toEqual({ claims: [] })
  const [url, init] = fetchMock.mock.calls[0]
  expect(url).toBe('/api/check')
  expect(init.method).toBe('POST')
  expect(init.body).toBe('{"text":"We earned Gold"}')
})
