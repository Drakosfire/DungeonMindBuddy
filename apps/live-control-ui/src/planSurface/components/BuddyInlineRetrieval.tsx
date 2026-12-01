import { useState } from 'react'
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

export function BuddyInlineRetrieval(binding: Binding) {
  const [open, setOpen] = useState(false)
  const { data, error, refresh } = useBuddyTurnInspection(binding, open)
  return <details className="buddy-inline-retrieval" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Retrieval trail</summary>
    {open && (error
      ? <><p role="alert">{error}</p><button type="button" onClick={refresh}>Retry trace read</button></>
      : data ? <SavedRetrieval attempts={data.attempts} /> : <p role="status">Loading retrieval trail…</p>)}
  </details>
}
