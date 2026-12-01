import { useState } from 'react'
import type { BuddyTurnContextTrace } from '../../api/buddyContextTraceTypes'
import { BuddyRetrievalReplay, replaySteps } from './BuddyRetrievalReplay'

export default function BuddySavedRetrieval({ attempts }: { attempts: readonly BuddyTurnContextTrace[] }) {
  const recorded = attempts.flatMap(trace => {
    const steps = replaySteps(trace)
    return steps.length ? [{ trace, steps }] : []
  }).reverse()

  if (!recorded.length) return <p>No retrieval trail was captured for this reply.</p>

  return recorded.map(({ trace, steps }) => recorded.length === 1
    ? <BuddyRetrievalReplay key={trace.trace_id} trace={trace} steps={steps} />
    : <SavedAttempt key={trace.trace_id} trace={trace} steps={steps} />)
}

function SavedAttempt({ trace, steps }: {
  trace: BuddyTurnContextTrace
  steps: ReturnType<typeof replaySteps>
}) {
  const [open, setOpen] = useState(false)
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Attempt {trace.attempt}</summary>
    {open && <BuddyRetrievalReplay trace={trace} steps={steps} />}
  </details>
}
