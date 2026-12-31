import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterAll, afterEach, beforeAll, expect, it, vi } from 'vitest'
import type { RetrievalFrame } from '../../api/buildConstructionStream'
import BuddyLiveRetrieval from './BuddyLiveRetrieval'
import { retrievalEdgeLabel } from './retrievalEdgeLabel'
import { graphTypeColor } from '../../localWorld/worldGraphCanvas/graphTypeStyles'

const dialogMethods = Object.getOwnPropertyDescriptors(HTMLDialogElement.prototype)
beforeAll(() => {
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.setAttribute('open', '') } },
    close: { configurable: true, value(this: HTMLDialogElement) { this.removeAttribute('open') } },
  })
})
afterAll(() => {
  for (const name of ['showModal', 'close']) {
    const original = dialogMethods[name]
    if (original) Object.defineProperty(HTMLDialogElement.prototype, name, original)
    else Reflect.deleteProperty(HTMLDialogElement.prototype, name)
  }
})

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

it('shows the received graph immediately with reduced motion', () => {
  vi.useFakeTimers()
  const original = Object.getOwnPropertyDescriptor(window, 'matchMedia')
  Object.defineProperty(window, 'matchMedia', { configurable: true, value: () => ({ matches: true }) })
  try {
    render(<BuddyLiveRetrieval frames={[
      { sequence: 1, stage: 'native_retrieval' },
      { sequence: 2, stage: 'hop', from_id: 'a', to_id: 'b', from_label: 'Caelynn', to_label: 'Mossglade' },
    ]} />)
    expect(screen.getByRole('button', { name: 'Mossglade' })).toBeVisible()
    expect(vi.getTimerCount()).toBe(0)
  } finally {
    if (original) Object.defineProperty(window, 'matchMedia', original)
    else Reflect.deleteProperty(window, 'matchMedia')
  }
})

it.each([
  [{ sequence: 1, stage: 'native_retrieval' }, 'World Graph search started.'],
  [{ sequence: 1, stage: 'source', operation: 'read', label: 'Session 1 recap' }, 'Started reading Session 1 recap'],
] as const)('describes the received event without announcing live work after settlement', (frame, label) => {
  render(<BuddyLiveRetrieval frames={[frame]} settled />)
  expect(screen.getByRole('region', { name: 'Recorded retrieval trail' })).toBeVisible()
  expect(screen.getByText(label)).toBeVisible()
  expect(screen.queryByRole('status')).toBeNull()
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

it('opens a visited node after the last hop and restores focus on Escape', () => {
  render(<BuddyLiveRetrieval frames={[
    { sequence: 1, stage: 'hop', from_id: 'a', to_id: 'b', from_label: 'Caelynn', to_label: 'Mossglade' },
  ]} />)
  const node = screen.getByRole('button', { name: 'Mossglade' })
  fireEvent.keyDown(node, { key: 'Enter' })
  const dialog = screen.getByRole('dialog', { name: 'Live retrieval node details' })
  expect(screen.getByRole('heading', { name: 'Mossglade' })).toBeInTheDocument()
  fireEvent(dialog, new Event('cancel', { cancelable: true }))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(node).toHaveFocus()
})

it('updates names in place without playing a separate beat', () => {
  const frames: RetrievalFrame[] = [
    { sequence: 1, stage: 'hop', from_id: 'a', to_id: 'b', from_label: 'Caelynn', to_label: null },
  ]
  const pending = render(<BuddyLiveRetrieval frames={frames} />)
  const unnamed = screen.getByRole('button', { name: 'Unnamed object' })
  pending.rerender(<BuddyLiveRetrieval frames={[...frames,
    { sequence: 2, stage: 'names', labels: { b: 'Mossglade' }, kinds: { b: 'dungeonbuddy:character' } },
  ]} />)
  expect(screen.getByRole('button', {name: 'Mossglade'})).toBe(unnamed)
  expect(unnamed.querySelector('.buddy-crawl__node--world')).toHaveStyle({fill: graphTypeColor('character')})
  expect(screen.getByText('Hop 1')).toBeInTheDocument()
})

it('shows bounded nearby links behind the real hop without turning them into steps', () => {
  const frames: RetrievalFrame[] = [
    {sequence: 1, stage: 'hop', from_id: 'root', to_id: 'hop', from_label: 'Root', to_label: 'Hop target',
      neighborhood: {
        revision_id: 'rev-1',
        nodes: [{node_id: 'root', label: 'Root', kind: 'character'}, {node_id: 'nearby', label: 'Nearby', kind: 'location'}],
        links: [{relationship_id: 'nearby-link', source_node_id: 'root', target_node_id: 'nearby'}],
      }},
  ]
  const {container} = render(<BuddyLiveRetrieval frames={frames} />)
  expect(screen.getByText('Sample of nearby World Graph')).toBeInTheDocument()
  expect(screen.getByText('Hop 1')).toBeInTheDocument()
  expect(container.querySelectorAll('.buddy-crawl__sample line')).toHaveLength(1)
  expect(container.querySelectorAll('[data-current-hop]')).toHaveLength(1)
  expect(screen.queryByRole('img', {name: 'Nearby'})).toBeNull()
})

it('orients recorded relationship text independently from the directed arrow', () => {
  vi.useFakeTimers()
  const {container} = render(<BuddyLiveRetrieval frames={[
    {sequence: 1, stage: 'hop', from_id: 'a', to_id: 'b', from_label: 'Caelynn', to_label: 'Duel',
      predicate: 'dungeonbuddy:participated_in', predicate_direction: 'incoming'},
    {sequence: 2, stage: 'hop', from_id: 'b', to_id: 'c', from_label: 'Duel', to_label: 'Arena'},
  ]} />)
  const relationship = screen.getByRole('img', {name: 'participated in, followed in reverse'})
  const line = relationship.querySelector('[marker-end]')!
  const readablePath = relationship.querySelector('defs path')!
  expect(relationship.querySelector('textPath')).toHaveTextContent('participated in')
  expect(readablePath.getAttribute('d')).not.toEqual(line.getAttribute('d'))
  expect(screen.getByText('participated in (incoming)')).toBeInTheDocument()
  act(() => vi.advanceTimersByTime(500))
  expect(relationship).toHaveAttribute('tabindex', '0')
  expect(container.querySelectorAll('.buddy-crawl__relationship-label')).toHaveLength(0)
  fireEvent.focus(relationship)
  expect(container.querySelectorAll('.buddy-crawl__relationship-label')).toHaveLength(1)
  fireEvent.blur(relationship)
  fireEvent.pointerOver(relationship)
  expect(relationship.querySelector('textPath')).toHaveTextContent('participated in')
})

it('routes a short reversed edge through a full-size readable span at narrow width', () => {
  const bounds = {left: -240, top: -230, right: 240, bottom: 230}
  const start = {x: 18, y: 0}
  const end = {x: -8, y: 10}
  const label = retrievalEdgeLabel(start, end, {x: 8, y: 35}, 'occurred at',
    bounds, {width: 260, height: 320}, [])
  const scale = 260 / 480
  expect(label.fontSize * scale).toBeCloseTo(12)
  expect(label.textLength * scale).toBeGreaterThan(75)
  expect(label.path).toMatch(/^M 18 0 .+ -8 10$/)
  expect(label.text).toBe('occurred at')
  const [, left, row, , right] = label.labelPath.split(' ')
  expect(Number(right) - Number(left)).toBeGreaterThan(label.textLength)
  expect(Number(row)).toBeGreaterThan(bounds.top)
})

it('routes a long upper edge inward when its wide label would clip', () => {
  const bounds = {left: -240, top: -230, right: 240, bottom: 230}
  const label = retrievalEdgeLabel({x: 200, y: -201}, {x: -200, y: -201}, {x: 0, y: -235},
    'occurred at', bounds, {width: 200, height: 320}, [])
  expect(label.path).toMatch(/^M 200 -201 .+ -200 -201$/)
  const row = Number(label.labelPath.split(' ')[2])
  expect(row - label.fontSize * 1.7).toBeGreaterThan(bounds.top)
})

it('keeps the first neighborhood in place when a later root supplies another branch', () => {
  vi.useFakeTimers()
  const frames: RetrievalFrame[] = [
    {sequence: 1, stage: 'hop', from_id: 'root', to_id: 'hop', from_label: 'Root', to_label: 'Hop target',
      neighborhood: {
        revision_id: 'rev-1',
        nodes: ['later', 'branch', 'root', 'nearby'].map(node_id => ({node_id, label: node_id, kind: 'location'})),
        links: [
          {relationship_id: 'first-sample', source_node_id: 'later', target_node_id: 'branch'},
          {relationship_id: 'second-sample', source_node_id: 'root', target_node_id: 'nearby'},
        ],
      }},
    {sequence: 2, stage: 'hop', from_id: 'later', to_id: 'other', from_label: 'Later root', to_label: 'Other target'},
  ]
  const {container} = render(<BuddyLiveRetrieval frames={frames} />)
  const nearby = container.querySelector('[data-sample-node="nearby"]')!
  const before = [nearby.getAttribute('cx'), nearby.getAttribute('cy')]
  expect(container.querySelector('[data-sample-node="branch"]')).toBeNull()
  act(() => vi.advanceTimersByTime(500))
  expect(container.querySelector('[data-sample-node="branch"]')).toBeInTheDocument()
  expect([nearby.getAttribute('cx'), nearby.getAttribute('cy')]).toEqual(before)
})
