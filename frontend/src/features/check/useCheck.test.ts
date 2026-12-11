import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { checkDraft } from '../../api/check'
import { ApiError } from '../../api/client'
import type { CheckResult } from '../../api/types'
import { makeResult } from '../../test/claims'
import { useCheck } from './useCheck'

vi.mock('../../api/check')

beforeEach(() => {
  vi.mocked(checkDraft).mockReset()
})

it('loads a result', async () => {
  const expected = makeResult([])
  vi.mocked(checkDraft).mockResolvedValue(expected)
  const { result } = renderHook(() => useCheck())
  act(() => result.current.run('draft'))
  expect(result.current.loading).toBe(true)
  await waitFor(() => expect(result.current.loading).toBe(false))
  expect(result.current.result).toEqual(expected)
})

it('never shows the last draft’s result beside an error', async () => {
  vi.mocked(checkDraft)
    .mockResolvedValueOnce(makeResult([]))
    .mockRejectedValueOnce(new ApiError(502, 'boom'))
  const { result } = renderHook(() => useCheck())
  act(() => result.current.run('one'))
  await waitFor(() => expect(result.current.result).not.toBeNull())
  act(() => result.current.run('two'))
  await waitFor(() => expect(result.current.error).toBe('boom'))
  expect(result.current.result).toBeNull()
  expect(result.current.loading).toBe(false)
})

it('starts one check at a time, since each one costs money', async () => {
  let finish!: (r: CheckResult) => void
  vi.mocked(checkDraft).mockImplementation(() => new Promise((r) => (finish = r)))
  const { result } = renderHook(() => useCheck())
  act(() => {
    result.current.run('one')
    result.current.run('one')
  })
  expect(checkDraft).toHaveBeenCalledTimes(1)
  await act(async () => finish(makeResult([])))
  act(() => result.current.run('two'))
  expect(checkDraft).toHaveBeenCalledTimes(2)
})
