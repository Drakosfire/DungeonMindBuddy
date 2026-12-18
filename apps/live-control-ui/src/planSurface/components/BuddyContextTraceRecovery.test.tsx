import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { BuddyContextTraceLoader } from './BuddyContextTraceLoader'
import { TraceTabContext } from './ConversationReplyDetails'
import { BuddyTurnInspection } from './BuddyTurnInspection'

vi.mock('./BuddyContextTrace', () => { throw new Error('missing viewer chunk') })

it('retains saved timing evidence when the trace module cannot load', async () => {
  const binding = { worldId: 'world', turnId: 'turn', conversationId: 'chat' }
  const load = vi.fn().mockResolvedValue({
    schema: 'dmb_agent_turn_context_trace_response_v1', world_id: 'world', turn_id: 'turn',
    attempts: [{
      schema: 'dmb_turn_context_trace_v1', trace_id: 'trace', world_id: 'world', turn_id: 'turn',
      conversation_id: 'chat', attempt: 1, closed_at: '2026-12-18T01:00:01Z',
      capture_status: 'complete', terminal_status: 'completed',
      observations: [null, { sequence: 0, elapsed_ms: 200, kind: {} }, { sequence: 1, elapsed_ms: 435, kind: 'provider_call', model: 'fixture', outcome: 'authorized' }],
    }],
  })
  const errors = vi.spyOn(console, 'error').mockImplementation(() => {})
  try {
    render(<TraceTabContext.Provider value="diagnostics">
      <BuddyTurnInspection {...binding} lifecycle="completed" load={load}>
        <BuddyContextTraceLoader {...binding} enabled replyDetails />
      </BuddyTurnInspection>
    </TraceTabContext.Provider>)
    await screen.findByRole('button', { name: 'Reload page' })
    fireEvent.click(screen.getByText(/Captured timings/))
    expect(screen.getByText(/435 ms · provider call · fixture · authorized/)).toBeVisible()
    expect(load).toHaveBeenCalledTimes(1)
  } finally {
    errors.mockRestore()
  }
})
