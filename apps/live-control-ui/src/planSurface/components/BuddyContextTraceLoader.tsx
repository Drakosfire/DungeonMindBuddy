import { useContext } from 'react'
import type { BuddyTurnContextTrace } from '../../api/buddyContextTraceTypes'
import { TraceFold, TraceTabContext } from './ConversationReplyDetails'
import { deferredComponent } from '../../ui/deferredComponent'
import { useBuddyTurnInspection } from './BuddyTurnInspection'

// Keep the timing record independent of the optional rich viewer.
function CapturedTimings({ trace }: { trace: BuddyTurnContextTrace | null }) {
  const tab = useContext(TraceTabContext)
  if (!Array.isArray(trace?.observations) || (tab && tab !== 'diagnostics' && tab !== 'timeline')) return null
  const events = trace.observations.filter(event => Number.isFinite(event?.elapsed_ms)
    && typeof event?.kind === 'string' && Number.isInteger(event.sequence))
  if (!events.length) return null
  return <details>
    <summary>Captured timings{Number.isInteger(trace.attempt) && <> · attempt {trace.attempt}</>}</summary>
    <ol>{events.map(event => <li key={event.sequence}>
      {event.elapsed_ms} ms · {event.kind.replaceAll('_', ' ')}
      {event.kind === 'provider_call' && typeof event.model === 'string' && typeof event.outcome === 'string' && <> · {event.model} · {event.outcome}</>}
    </li>)}</ol>
  </details>
}

const BuddyContextTrace = deferredComponent(
  () => import('./BuddyContextTrace').then(module => ({default: module.BuddyContextTrace})),
  'execution trace',
  {
    reloadAfterLoadFailure: true,
    fallbackActions: ({ trace }) => <CapturedTimings trace={trace} />,
  },
)

interface Props {
  replyDetails?: boolean
  omitEvidence?: boolean
  enabled: boolean
  worldId: string
  turnId: string
  conversationId: string
}

export function BuddyContextTraceLoader({ enabled, worldId, turnId, conversationId, replyDetails, omitEvidence }: Props) {
  const tab = useContext(TraceTabContext)
  const evidenceOnly = omitEvidence && tab === 'evidence'
  const { data, error: message, refresh, running } = useBuddyTurnInspection({ worldId, conversationId, turnId }, enabled && !evidenceOnly)
  // Inline retrieval owns the Evidence read. Reuse its loaded attempt for
  // the toolbar portal without duplicating retrieval content or demand.
  if (!enabled || (evidenceOnly && !data?.attempts.length)) return null
  const error = message ? <div><p role="alert">{message}</p><button type="button" onClick={refresh}>Retry trace read</button></div> : null
  if (error && !data) return error
  if (!data) return <p role="status">Loading execution trace…</p>
  const latest = data.attempts.at(-1)
  const earlier = data.attempts.slice(0, -1).reverse()
  const incomplete = !running && (!latest || latest.closed_at == null || latest.capture_status === 'incomplete')
  const captureControls = error ?? ((!replyDetails || incomplete) && <button type="button" onClick={refresh}>Refresh trace</button>)
  const content = <>{captureControls}
    {!latest && running ? <p role="status">Trace capture has not started yet.</p>
      : <DebugAttempt key={latest?.trace_id} trace={latest ?? null} running={running} replyDetails={replyDetails} />}
    {earlier.length > 0 && <details hidden={replyDetails && tab !== null && tab !== 'diagnostics'}>
      <summary>Earlier trace attempts</summary>
      {earlier.map(trace => <details key={trace.trace_id}>
        <summary>Attempt {trace.attempt}</summary>
        <DebugAttempt trace={trace} running={false} />
      </details>)}
    </details>}
  </>
  return <div hidden={evidenceOnly}>{replyDetails ? content : <TraceFold>{content}</TraceFold>}</div>
}

function DebugAttempt({ trace, running, replyDetails }: { trace: BuddyTurnContextTrace | null; running: boolean; replyDetails?: boolean }) {
  return <BuddyContextTrace trace={trace} ownerActive={running} replyDetails={replyDetails} />
}
