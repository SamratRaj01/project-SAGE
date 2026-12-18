import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { askQuestion } from '../../api/ask'
import { ApiError } from '../../api/client'
import type { Answer } from '../../api/types'
import { found } from '../../test/answers'
import { useAsk } from './useAsk'

vi.mock('../../api/ask')

beforeEach(() => {
  vi.mocked(askQuestion).mockReset()
})

it('loads an answer', async () => {
  vi.mocked(askQuestion).mockResolvedValue(found)
  const { result } = renderHook(() => useAsk())
  act(() => result.current.run('q'))
  expect(result.current.loading).toBe(true)
  await waitFor(() => expect(result.current.loading).toBe(false))
  expect(result.current.result).toEqual(found)
})

it('never shows the last answer beside an error', async () => {
  vi.mocked(askQuestion)
    .mockResolvedValueOnce(found)
    .mockRejectedValueOnce(new ApiError(502, 'boom'))
  const { result } = renderHook(() => useAsk())
  act(() => result.current.run('one'))
  await waitFor(() => expect(result.current.result).not.toBeNull())
  act(() => result.current.run('two'))
  await waitFor(() => expect(result.current.error).toBe('boom'))
  expect(result.current.result).toBeNull()
})

it('asks one question at a time, since each one costs money', async () => {
  let finish!: (a: Answer) => void
  vi.mocked(askQuestion).mockImplementation(() => new Promise((r) => (finish = r)))
  const { result } = renderHook(() => useAsk())
  act(() => {
    result.current.run('one')
    result.current.run('one')
  })
  expect(askQuestion).toHaveBeenCalledTimes(1)
  await act(async () => finish(found))
  act(() => result.current.run('two'))
  expect(askQuestion).toHaveBeenCalledTimes(2)
})
