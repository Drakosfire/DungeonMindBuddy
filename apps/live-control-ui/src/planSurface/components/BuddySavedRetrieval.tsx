import { useState } from 'react'
import type { BuddyTurnContextTrace } from '../../api/buddyContextTraceTypes'
import { BuddyRetrievalReplay, replaySteps } from './BuddyRetrievalReplay'

export default function BuddySavedRetrieval({ attempts, graphFirst = false }: { attempts: readonly BuddyTurnContextTrace[]; graphFirst?: boolean }) {
  const recorded = attempts.flatMap(trace => {
    const steps = replaySteps(trace)
    return steps.length ? [{ trace, steps }] : []
  }).reverse()

  if (!recorded.length) return <p>No retrieval trail was captured for this reply.</p>

  if (graphFirst) return <EvidenceAttemptPicker recorded={recorded} />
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

function EvidenceAttemptPicker({ recorded }: {
  recorded: {trace: BuddyTurnContextTrace; steps: ReturnType<typeof replaySteps>}[]
}) {
  const [selected, setSelected] = useState('')
  const {trace, steps} = recorded.find(item => item.trace.trace_id === selected) ?? recorded[0]
  return <>
    {recorded.length > 1 && <label>Attempt <select value={trace.trace_id} onChange={event => setSelected(event.target.value)}>
      {recorded.map(item => <option key={item.trace.trace_id} value={item.trace.trace_id}>{item.trace.attempt}</option>)}
    </select></label>}
    <BuddyRetrievalReplay key={trace.trace_id} trace={trace} steps={steps} graphFirst />
  </>
}
