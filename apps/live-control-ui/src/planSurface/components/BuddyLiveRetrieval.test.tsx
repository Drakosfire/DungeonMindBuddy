import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import type { RetrievalFrame } from '../../api/buildConstructionStream'
import BuddyLiveRetrieval from './BuddyLiveRetrieval'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

it('holds each visible beat and stops its timer when the pending reply ends', () => {
  vi.useFakeTimers()
  const frames: RetrievalFrame[] = [
    { sequence: 1, stage: 'intent', options: ['anchored', 'source_lookup'], selected: 'source_lookup' },
    { sequence: 2, stage: 'native_retrieval' },
    { sequence: 3, stage: 'hop', from_id: 'a', to_id: 'b', from_label: 'Caelynn', to_label: 'Mossglade' },
    { sequence: 4, stage: 'pruning', total: 2, labels: ['Unrelated chamber'] },
    { sequence: 5, stage: 'hop', from_id: 'b', to_id: 'c', from_label: 'Mossglade', to_label: 'Name tiles' },
  ]
  const pending = render(<BuddyLiveRetrieval frames={frames} />)
  act(() => vi.advanceTimersByTime(499))
  expect(screen.getByText('Look up World sources')).toBeTruthy()
  act(() => vi.advanceTimersByTime(1))
  expect(screen.getByText('Searching the World Graph…')).toBeTruthy()
  act(() => vi.advanceTimersByTime(500))
  expect(screen.getByText('Hop 1')).toBeTruthy()
  expect(pending.container.querySelectorAll('.buddy-retrieval-replay__hop')).toHaveLength(1)
  expect(screen.queryByLabelText('Name tiles')).toBeNull()
  act(() => vi.advanceTimersByTime(500))
  expect(screen.getByText('Buddy excluded 2 candidates during relevance review.')).toBeTruthy()
  expect(screen.getByText('Unrelated chamber')).toBeTruthy()
  expect(screen.getByText('1 more excluded.')).toBeTruthy()
  expect(pending.container.querySelectorAll('.buddy-retrieval-replay__hop')).toHaveLength(1)
  act(() => vi.advanceTimersByTime(500))
  expect(screen.getByText('Hop 2')).toBeTruthy()
  expect(pending.container.querySelectorAll('.buddy-retrieval-replay__hop')).toHaveLength(2)
  pending.rerender(<p>Reply ready</p>)
  expect(screen.getByText('Reply ready')).toBeTruthy()
  expect(vi.getTimerCount()).toBe(0)
})

it('shows saved-source operations before any recorded graph hop', () => {
  vi.useFakeTimers()
  const pending = render(<BuddyLiveRetrieval frames={[
    { sequence: 1, stage: 'source', operation: 'search', label: null },
    { sequence: 2, stage: 'source', operation: 'read', label: 'Session 1 recap' },
  ]} />)
  expect(screen.getByText('Searching saved World sources…')).toBeTruthy()
  act(() => vi.advanceTimersByTime(500))
  expect(screen.getByText('Reading Session 1 recap')).toBeTruthy()
  expect(pending.container.querySelectorAll('.buddy-retrieval-replay__hop')).toHaveLength(0)
})
