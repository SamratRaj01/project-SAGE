import { renderHook, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client'
import { getHealth } from '../../api/search'
import { useLibraryInfo } from './useLibraryInfo'

vi.mock('../../api/search')

it('returns library info', async () => {
  const info = { status: 'ok', chunks: 3, sources: ['X'] }
  vi.mocked(getHealth).mockResolvedValue(info)
  const { result } = renderHook(() => useLibraryInfo())
  await waitFor(() => expect(result.current.info).toEqual(info))
  expect(result.current.error).toBeNull()
})

it('returns the error message', async () => {
  vi.mocked(getHealth).mockRejectedValue(new ApiError(0, 'down'))
  const { result } = renderHook(() => useLibraryInfo())
  await waitFor(() => expect(result.current.error).toBe('down'))
  expect(result.current.info).toBeNull()
})
