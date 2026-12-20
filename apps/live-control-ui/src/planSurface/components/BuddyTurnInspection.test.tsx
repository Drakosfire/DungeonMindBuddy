import { ConversationReplyDetails } from './ConversationReplyDetails'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { BuddyTurnInspection, TraceVisible, useBuddyTurnInspection } from './BuddyTurnInspection'
import type { WorldAgentTurnContextTraceResponse } from '../../api/buddyContextTraceTypes'
import { startReadWave } from '../../api/inFlightReads'
import { setNativeGraphAccessToken } from '../../api/liveApi'

const binding = { worldId: 'world', conversationId: 'conversation', turnId: 'turn', lifecycle: 'completed' as const }
function response(id = 'captured', current = binding, recording = false): WorldAgentTurnContextTraceResponse {
  return { schema: 'dmb_agent_turn_context_trace_response_v1', world_id: current.worldId, turn_id: current.turnId,
    attempts: [{ schema: 'dmb_turn_context_trace_v1', trace_id: id, world_id: current.worldId,
      conversation_id: current.conversationId, turn_id: current.turnId, attempt: 1, execution_start_sequence: 0,
      started_at: '2026-10-13T00:00:00Z', closed_at: recording ? null : '2026-10-13T00:00:01Z',
      terminal_status: recording ? null : 'completed', capture_status: recording ? 'recording' : 'complete',
      capture_failure_code: null, observations: [] }] }
}
function Probe({ name, enabled, current = binding }: { name: string; enabled: boolean; current?: typeof binding }) {
  const value = useBuddyTurnInspection(current, enabled)
  return enabled ? <section aria-label={name}><p>{name}: {value.data?.attempts[0]?.trace_id ?? 'loading'}</p>
    {value.error && <p role="alert">{value.error}</p>}<button onClick={value.refresh}>Refresh {name}</button></section> : null
}
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>(done => { resolve = done }); return { promise, resolve } }
afterEach(() => vi.useRealTimers())

describe('one captured observation for an inspected turn', () => {
  it('shares Debug and Prompt demand, retains a closed observation, and explicitly refreshes new attempts', async () => {
    const load = vi.fn().mockResolvedValueOnce(response('first')).mockResolvedValue(response('new-attempt'))
    const view = render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /><Probe name="Prompt" enabled={false} /></BuddyTurnInspection>)
    await screen.findByText('Debug: first')
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /><Probe name="Prompt" enabled /></BuddyTurnInspection>)
    await screen.findByText('Prompt: first')
    expect(load).toHaveBeenCalledTimes(1)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /><Probe name="Prompt" enabled={false} /></BuddyTurnInspection>)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /><Probe name="Prompt" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: first')
    expect(load).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'Refresh Prompt' }))
    await screen.findByText('Debug: new-attempt')
    expect(screen.getByText('Prompt: new-attempt')).toBeInTheDocument()
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('reacquires when the owning turn lifecycle reveals a new attempt', async () => {
    const load = vi.fn().mockResolvedValueOnce(response('closed-attempt'))
      .mockResolvedValueOnce(response('recording-attempt', binding, true)).mockResolvedValue(response('new-terminal'))
    const view = render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: closed-attempt')
    view.rerender(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: recording-attempt')
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: new-terminal')
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('keeps a mismatched or disabled consumer from acquiring private bytes', async () => {
    const load = vi.fn().mockResolvedValue(response())
    render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled current={{...binding, turnId:'foreign'}} /><Probe name="Prompt" enabled={false} /></BuddyTurnInspection>)
    await screen.findByRole('alert')
    await act(async () => {})
    expect(load).not.toHaveBeenCalled()
  })

  it('closing one pending consumer preserves the other; closing both cancels and fences the late body', async () => {
    const old = deferred<WorldAgentTurnContextTraceResponse>()
    const load = vi.fn().mockReturnValueOnce(old.promise).mockResolvedValue(response('fresh'))
    const view = render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /><Probe name="Prompt" enabled /></BuddyTurnInspection>)
    await waitFor(() => expect(load).toHaveBeenCalledTimes(1))
    const signal = load.mock.calls[0][2] as AbortSignal
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /><Probe name="Prompt" enabled /></BuddyTurnInspection>)
    expect(signal.aborted).toBe(false)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /><Probe name="Prompt" enabled={false} /></BuddyTurnInspection>)
    expect(signal.aborted).toBe(true)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /><Probe name="Prompt" enabled={false} /></BuddyTurnInspection>)
    await screen.findByText('Debug: fresh')
    await act(async () => old.resolve(response('late-private')))
    expect(screen.queryByText('Debug: late-private')).not.toBeInTheDocument()
  })

  it('keeps one poller between closed attempts until the owning turn ends', async () => {
    vi.useFakeTimers()
    const serialize = vi.fn(() => response('next-attempt'))
    const next = { ...response('next-attempt'), toJSON: serialize }
    const load = vi.fn().mockResolvedValueOnce(response('closed-first')).mockResolvedValue(next)
    const view=render(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled /><Probe name="Prompt" enabled /></BuddyTurnInspection>)
    await act(async () => {})
    expect(load).toHaveBeenCalledTimes(1)
    await act(async () => vi.advanceTimersByTimeAsync(4000))
    expect(load).toHaveBeenCalledTimes(3)
    expect(screen.getByText('Debug: next-attempt')).toBeInTheDocument()
    expect(screen.getByText('Prompt: next-attempt')).toBeInTheDocument()
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /><Probe name="Prompt" enabled /></BuddyTurnInspection>)
    await act(async () => {})
    await act(async () => vi.advanceTimersByTimeAsync(10000))
    expect(load).toHaveBeenCalledTimes(4)
    expect(serialize).not.toHaveBeenCalled()
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /></BuddyTurnInspection>)
    expect(serialize).toHaveBeenCalledTimes(1)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    expect(screen.getByText('Debug: next-attempt')).toBeInTheDocument()
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /></BuddyTurnInspection>)
    expect(serialize).toHaveBeenCalledTimes(1)
  })

  it.each(['empty', 'unclosed', 'incomplete'] as const)('does not poll a terminal %s capture and reacquires after close', async mode => {
    vi.useFakeTimers()
    const data=response('partial',binding,mode==='unclosed')
    if(mode==='empty') data.attempts=[]
    if(mode==='incomplete') data.attempts[0].capture_status='incomplete'
    const load=vi.fn().mockResolvedValue(data)
    const view=render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await act(async()=>{})
    await act(async()=>vi.advanceTimersByTimeAsync(4000))
    expect(load).toHaveBeenCalledTimes(1)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /></BuddyTurnInspection>)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await act(async()=>{})
    expect(load).toHaveBeenCalledTimes(2)
    fireEvent.click(screen.getByRole('button',{name:'Refresh Debug'}))
    await act(async()=>{})
    await act(async()=>vi.advanceTimersByTimeAsync(4000))
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('reacquires an active small closed capture when inspection is reopened', async () => {
    vi.useFakeTimers()
    const load=vi.fn().mockResolvedValue(response('between-attempts'))
    const view=render(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await act(async()=>{})
    view.rerender(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled={false} /></BuddyTurnInspection>)
    view.rerender(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await act(async()=>{})
    expect(load).toHaveBeenCalledTimes(2)
  })

  it.each(['credential', 'mutation'])('hides retained private bytes on a %s wave and rejects the previous completion', async kind => {
    let credential = 0
    const advance = () => kind === 'credential' ? setNativeGraphAccessToken(`inspection-credential-${++credential}`) : startReadWave()
    const retired = deferred<WorldAgentTurnContextTraceResponse>(), fresh = deferred<WorldAgentTurnContextTraceResponse>()
    const load = vi.fn().mockResolvedValueOnce(response('private-old')).mockReturnValueOnce(retired.promise).mockReturnValueOnce(fresh.promise)
    render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: private-old')
    act(advance)
    expect(screen.queryByText('Debug: private-old')).not.toBeInTheDocument()
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2))
    act(advance)
    await waitFor(() => expect(load).toHaveBeenCalledTimes(3))
    expect((load.mock.calls[1][2] as AbortSignal).aborted).toBe(true)
    await act(async () => fresh.resolve(response('new-authority')))
    await act(async () => retired.resolve(response('late-old-authority')))
    expect(screen.getByText('Debug: new-authority')).toBeInTheDocument()
    expect(screen.queryByText('Debug: late-old-authority')).not.toBeInTheDocument()
  })

  it.each(['worldId', 'conversationId', 'turnId'] as const)('fences %s ABA and never admits the first owner after returning', async field => {
    const old = deferred<WorldAgentTurnContextTraceResponse>()
    const other = { ...binding, [field]: 'other' }
    const load = vi.fn().mockReturnValueOnce(old.promise).mockResolvedValueOnce(response('other', other)).mockResolvedValueOnce(response('returned'))
    const view = render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await waitFor(() => expect(load).toHaveBeenCalledTimes(1))
    view.rerender(<BuddyTurnInspection {...other} load={load}><Probe name="Debug" enabled current={other} /></BuddyTurnInspection>)
    await screen.findByText('Debug: other')
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: returned')
    await act(async () => old.resolve(response('retired-A')))
    expect(screen.queryByText('Debug: retired-A')).not.toBeInTheDocument()
  })

  it('releases oversized closed snapshots while preserving active display and truthful refresh failure', async () => {
    const large = response('large')
    large.attempts[0].observations = [{ kind: 'context_snapshot', sequence: 0, elapsed_ms: 0, stage: 'before',
      materials: [{ item_id: 'large', state: 'model_context', role: 'user', text: '界'.repeat(90000) }] }]
    const load = vi.fn().mockResolvedValueOnce(large).mockResolvedValueOnce(response('reopened'))
      .mockRejectedValueOnce(new Error('offline')).mockResolvedValue(response('retried'))
    const view = render(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: large')
    expect(load).toHaveBeenCalledTimes(1)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled={false} /></BuddyTurnInspection>)
    view.rerender(<BuddyTurnInspection {...binding} load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>)
    await screen.findByText('Debug: reopened')
    fireEvent.click(screen.getByRole('button', { name: 'Refresh Debug' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('The message will not be resent')
    expect(screen.getByText('Debug: reopened')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Refresh Debug' }))
    await screen.findByText('Debug: retried')
    expect(load).toHaveBeenCalledTimes(4)
  })
})

it('continues read-only observation beyond initial misses and preserves established progress across a transient failure',async()=>{
  vi.useFakeTimers();
  const load=vi.fn();
  for(let count=0;count<6;count++)load.mockRejectedValueOnce(new Error('capture not ready'));
  load.mockResolvedValueOnce(response('live')).mockRejectedValueOnce(new Error('offline')).mockResolvedValue(response('recovered'));
  render(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>);
  await act(async()=>{});
  await act(async()=>vi.advanceTimersByTimeAsync(12000));
  expect(load).toHaveBeenCalledTimes(7);expect(screen.getByText('Debug: live')).toBeInTheDocument();
  await act(async()=>vi.advanceTimersByTimeAsync(2000));
  expect(screen.getByText('Debug: live')).toBeInTheDocument();expect(screen.getByRole('alert')).toBeInTheDocument();
  await act(async()=>vi.advanceTimersByTimeAsync(2000));
  expect(screen.getByText('Debug: recovered')).toBeInTheDocument();expect(screen.queryByRole('alert')).toBeNull();
});

it.each([401,403])('stops automatic trace reads on authorization refusal %s',async status=>{
  vi.useFakeTimers();const load=vi.fn().mockRejectedValue(Object.assign(new Error('unauthorized'),{status}));
  render(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>);
  await act(async()=>{});await act(async()=>vi.advanceTimersByTimeAsync(20000));expect(load).toHaveBeenCalledTimes(1);
});


it('retains recorded activity during delayed phase reads and reads the terminal failure without polling it', async () => {
  vi.useFakeTimers();
  const next = deferred<WorldAgentTurnContextTraceResponse>();
  const terminal = deferred<WorldAgentTurnContextTraceResponse>();
  const load = vi.fn().mockResolvedValueOnce(response('accepted-trace', binding, true))
    .mockReturnValueOnce(next.promise).mockReturnValueOnce(terminal.promise);
  const view = render(<BuddyTurnInspection {...binding} lifecycle="accepted" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>);
  await act(async () => {});
  view.rerender(<BuddyTurnInspection {...binding} lifecycle="running" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>);
  await act(async () => {});
  expect(screen.getByText('Debug: accepted-trace')).toBeInTheDocument();
  await act(async () => next.resolve(response('running-trace', binding, true)));
  view.rerender(<BuddyTurnInspection {...binding} lifecycle="failed" load={load}><Probe name="Debug" enabled /></BuddyTurnInspection>);
  await act(async () => {});
  expect(screen.getByText('Debug: running-trace')).toBeInTheDocument();
  const failed = response('failed-trace'); failed.attempts[0].terminal_status = 'failed';
  await act(async () => terminal.resolve(failed));
  expect(screen.getByText('Debug: failed-trace')).toBeInTheDocument();
  await act(async () => vi.advanceTimersByTimeAsync(10000));
  expect(load).toHaveBeenCalledTimes(3);
});

it('retires offscreen trace data immediately but defers replacement until visible', async () => {
  let intersect!: (visible: boolean) => void
  vi.stubGlobal('IntersectionObserver', class {
    constructor(callback: (entries: {isIntersecting: boolean}[]) => void) {
      intersect = visible => callback([{isIntersecting: visible}])
    }
    observe() {}
    disconnect() {}
  })
  try {
    const load = vi.fn().mockResolvedValueOnce(response('old')).mockResolvedValue(response('fresh'))
    render(<BuddyTurnInspection {...binding} load={load}>
      <ConversationReplyDetails id="trace" open onOpenChange={() => {}} loaded load={async () => {}}>
        <Probe name="Debug" enabled />
      </ConversationReplyDetails>
    </BuddyTurnInspection>)
    act(() => intersect(true))
    await screen.findByText('Debug: old')
    act(() => intersect(false))
    await act(async () => { startReadWave() })
    await act(async () => { startReadWave() })
    expect(screen.getByText('Debug: loading')).toBeInTheDocument()
    expect(load).toHaveBeenCalledTimes(1)
    act(() => intersect(true))
    await screen.findByText('Debug: fresh')
    expect(load).toHaveBeenCalledTimes(2)
  } finally {
    vi.unstubAllGlobals()
  }
})

it('polls offscreen while running and defers invalidated terminal reads', async () => {
  vi.useFakeTimers()
  const load = vi.fn().mockResolvedValue(response())
  const view = (lifecycle: 'running' | 'completed', visible: boolean) =>
    <BuddyTurnInspection {...binding} lifecycle={lifecycle} load={load}>
      <TraceVisible.Provider value={visible}><Probe name="Debug" enabled /></TraceVisible.Provider>
    </BuddyTurnInspection>
  const reader = render(view('running', false))
  await act(async () => {})
  await act(async () => vi.advanceTimersByTimeAsync(2000))
  expect(load).toHaveBeenCalledTimes(2)
  reader.rerender(view('completed', false))
  await act(async () => {})
  const count = load.mock.calls.length
  await act(async () => { startReadWave() })
  await act(async () => vi.advanceTimersByTimeAsync(4000))
  expect(load).toHaveBeenCalledTimes(count)
  reader.rerender(view('completed', true))
  await act(async () => {})
  expect(load).toHaveBeenCalledTimes(count + 1)
})

it.each(['none', 'click', 'arrow'])('coalesces reads during Send unless the reader selects a tab (%s)', async interact => {
  const load = vi.fn().mockResolvedValueOnce(response('old')).mockResolvedValue(response('fresh'))
  const view = (sending: boolean) =>
    <BuddyTurnInspection {...binding} load={load}>
      <ConversationReplyDetails id="trace" open sending={sending} onOpenChange={() => {}} loaded load={async () => {}}>
        <Probe name="Debug" enabled />
      </ConversationReplyDetails>
    </BuddyTurnInspection>
  const reader = render(view(false))
  await screen.findByText('Debug: old')
  reader.rerender(view(true))
  await act(async () => { startReadWave() })
  await act(async () => { startReadWave() })
  expect(screen.getByText('Debug: loading')).toBeInTheDocument()
  expect(load).toHaveBeenCalledTimes(1)
  const tab = screen.getByRole('tab', {name: 'Evidence'})
  fireEvent.keyDown(tab, {key: 'Tab'})
  await act(async () => {})
  expect(load).toHaveBeenCalledTimes(1)
  if (interact !== 'none') {
    if (interact === 'arrow') fireEvent.keyDown(tab, {key: 'ArrowRight'})
    else fireEvent.click(screen.getByRole('tab', {name: 'Diagnostics'}))
    await screen.findByText('Debug: fresh')
  }
  reader.rerender(view(false))
  await screen.findByText('Debug: fresh')
  expect(load).toHaveBeenCalledTimes(2)
})

it('distinguishes a restored open Diagnostics panel from a new open during Send', async () => {
  const load = vi.fn().mockResolvedValue(response('fresh'))
  const remember = vi.fn()
  const view = (key: string, open: boolean, sending: boolean) =>
    <BuddyTurnInspection key={key} {...binding} load={load}>
      <ConversationReplyDetails id="trace" open={open} sending={sending} onOpenChange={(next, tab) => remember(next ? tab : undefined)}
        initialTab={remember.mock.lastCall?.[0]} onTabChange={remember} loaded load={async () => {}}>
        <Probe name="Debug" enabled={open} />
      </ConversationReplyDetails>
    </BuddyTurnInspection>
  const reader = render(view('preview', true, false))
  await screen.findByText('Debug: fresh')
  fireEvent.keyDown(screen.getByRole('tab', {name: 'Evidence'}), {key: 'End'})
  const details = screen.getByText('Trace').closest('details')!
  details.open = false
  fireEvent(details, new Event('toggle'))
  expect(remember.mock.lastCall?.[0]).toBeUndefined()
  reader.rerender(view('preview', false, false))
  details.open = true
  fireEvent(details, new Event('toggle'))
  expect(remember.mock.lastCall?.[0]).toBe('diagnostics')
  reader.rerender(view('preview', true, false))
  reader.rerender(view('saved', true, true))
  fireEvent(screen.getByText('Trace').closest('details')!, new Event('toggle'))
  await act(async () => { startReadWave() })
  expect(screen.getByRole('tab', {name: 'Diagnostics', selected: true})).toBeInTheDocument()
  expect(load).toHaveBeenCalledTimes(1)
  reader.rerender(view('saved', false, true))
  reader.rerender(view('saved', true, true))
  await screen.findByText('Debug: fresh')
  expect(load).toHaveBeenCalledTimes(2)
})
