import { afterEach, expect, it, vi } from 'vitest'
import { askQuestion } from './ask'

afterEach(() => vi.unstubAllGlobals())

it('POSTs the question as JSON', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response('{"found":false}', { status: 200 }))
  vi.stubGlobal('fetch', fetchMock)
  await expect(askQuestion('Score?')).resolves.toEqual({ found: false })
  const [url, init] = fetchMock.mock.calls[0]
  expect(url).toBe('/api/ask')
  expect(init.method).toBe('POST')
  expect(init.body).toBe('{"question":"Score?"}')
})
