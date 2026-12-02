import { useContext, useState, type ReactNode } from 'react'
import { TraceTabContext } from './ConversationReplyDetails'
import { useBuddyTurnInspection } from './BuddyTurnInspection'
import { deferredComponent } from '../../ui/deferredComponent'

const SavedRetrieval = deferredComponent(
  () => import('./BuddySavedRetrieval'),
  'retrieval trail',
)

interface Binding {
  worldId: string
  conversationId: string
  turnId: string
}

export function BuddyInlineRetrieval({ evidence, citations, ...binding }: Binding & { evidence?: boolean; citations?: ReactNode }) {
  const tab = useContext(TraceTabContext)
  const [open, setOpen] = useState(false)
  const { data, error, refresh } = useBuddyTurnInspection(binding, evidence ? tab === 'evidence' : open)
  if (evidence) return tab === 'evidence' ? <section aria-label="Retrieval evidence" className="buddy-evidence-viewer">
    {error ? <><p role="alert">{error}</p><button type="button" onClick={refresh}>Retry trace read</button></>
      : data ? <SavedRetrieval attempts={data.attempts} graphFirst /> : <p role="status">Loading retrieval trail…</p>}
    {citations}
  </section> : null
  return <details className="buddy-inline-retrieval" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Retrieval trail</summary>
    {open && (error
      ? <><p role="alert">{error}</p><button type="button" onClick={refresh}>Retry trace read</button></>
      : data ? <SavedRetrieval attempts={data.attempts} /> : <p role="status">Loading retrieval trail…</p>)}
  </details>
}
