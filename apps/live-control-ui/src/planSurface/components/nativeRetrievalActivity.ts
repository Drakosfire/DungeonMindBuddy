import type { BuddyTraceObservation, NativeGraphReadProgress, NativeSourceReadProgress } from '../../api/buddyContextTraceTypes'

export function nativeGraphReadActivity(read: NativeGraphReadProgress, running: boolean): string {
  const subject = read.record_kind === 'assertion' ? 'selected Graph assertions' : 'selected Graph statements'
  if (read.status === 'granted') return running && read.current
    ? `Reading ${subject}…` : `No read outcome was recorded for ${subject}.`
  if (read.status === 'partial') return `The ${subject} read returned incomplete support.`
  return `Read ${subject}.`
}

export function nativeSourceReadActivity(read: NativeSourceReadProgress, running: boolean): string {
  if (read.operation === 'search') {
    if (read.status === 'granted') return running && read.current
      ? 'Searching saved World sources…' : 'No source search outcome was recorded.'
    if (read.status === 'partial') return 'Source search returned incomplete results.'
    return 'Finished searching saved World sources.'
  }
  const label = read.label || 'a saved World source'
  if (read.status === 'granted') return running ? `Queued ${label} for reading…` : `No read outcome was recorded for ${label}.`
  if (read.status === 'unavailable') return `Could not read complete support from ${label}.`
  return `Read ${label}.`
}

/** Display-only projections of the native owner's issued operation. */
export function nativeRetrievalActivity(event: BuddyTraceObservation): string | null {
  if (event.kind !== 'context_decision') return null
  if (/^native_source_(section|document)_read_progress_v3$/.test(event.policy_version)) {
    const label = event.item_ids[1]?.trim()
    return event.action === 'expanded' && event.item_ids.length === 2 && label
      ? `Queued ${label} for reading…` : null
  }
  const named = event.policy_version.startsWith('native_source_') && event.policy_version.endsWith('_progress_v2')
  if (event.item_ids.length !== (named ? 2 : 1)) return null
  const subjects: Record<string, string> = {
    native_source_search_progress_v1: 'retained source search',
    native_source_section_read_progress_v1: 'selected source section',
    native_source_document_read_progress_v1: 'selected source document',
  }
  const subject = subjects[named ? event.policy_version.replace(/_v2$/, '_v1') : event.policy_version]
  if (!subject) return null
  if (named) {
    const label = event.item_ids[1]
    if (!label.trim()) return null
    const search = event.policy_version === 'native_source_search_progress_v2'
    if (event.reason_code === 'unavailable') return search
      ? `Source search unavailable for “${label}”.` : `Could not read complete support from ${label}.`
    if (event.action === 'expanded') return search ? `Searching sources for “${label}”…` : `Reading ${label}…`
    if (event.action === 'retrieved') return search ? `Finished source search for “${label}”.` : `Read ${label}.`
    return null
  }
  if (event.reason_code === 'unavailable') return event.policy_version === 'native_source_search_progress_v1'
    ? 'Retained source search was unavailable.' : `The ${subject} read returned incomplete support.`
  if (event.action === 'expanded') return event.policy_version === 'native_source_search_progress_v1'
    ? 'Searching retained source sections…' : `Reading ${subject}…`
  if (event.action === 'retrieved') return event.policy_version === 'native_source_search_progress_v1'
    ? 'Retained source search completed.' : `Read ${subject}.`
  return null
}
