import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client'
import { search } from '../../api/search'
import type { SearchResult } from '../../api/types'
import { useSearch } from './useSearch'

vi.mock('../../api/search')

const hit = (id: string): SearchResult => ({ id, text: id, source: 'X', chunk_index: 0, score: 1 })

beforeEach(() => vi.mocked(search).mockReset())

it('loads results', async () => {
  vi.mocked(search).mockResolvedValue([hit('a')])
  const { result } = renderHook(() => useSearch())
  expect(result.current.searched).toBe(false)
  act(() => result.current.run({ query: 'q' }))
  expect(result.current.loading).toBe(true)
  await waitFor(() => expect(result.current.loading).toBe(false))
  expect(result.current.results).toEqual([hit('a')])
  expect(result.current.searched).toBe(true)
  expect(result.current.error).toBeNull()
})

it('reports errors and clears results', async () => {
  vi.mocked(search).mockResolvedValueOnce([hit('a')]).mockRejectedValueOnce(new ApiError(422, 'boom'))
  const { result } = renderHook(() => useSearch())
  act(() => result.current.run({ query: 'q' }))
  await waitFor(() => expect(result.current.results).toHaveLength(1))
  act(() => result.current.run({ query: 'q2' }))
  await waitFor(() => expect(result.current.error).toBe('boom'))
  expect(result.current.results).toEqual([])
  expect(result.current.loading).toBe(false)
})

it('keeps the latest query when an older response arrives last', async () => {
  let resolveFirst!: (r: SearchResult[]) => void
  vi.mocked(search)
    .mockImplementationOnce(() => new Promise((r) => (resolveFirst = r)))
    .mockResolvedValueOnce([hit('second')])
  const { result } = renderHook(() => useSearch())
  act(() => result.current.run({ query: 'first' }))
  act(() => result.current.run({ query: 'second' }))
  await waitFor(() => expect(result.current.results).toEqual([hit('second')]))
  await act(async () => resolveFirst([hit('first')]))
  expect(result.current.results).toEqual([hit('second')])
})
