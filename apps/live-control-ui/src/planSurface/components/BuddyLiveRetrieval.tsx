import { useEffect, useMemo, useRef, useState } from 'react'
import type { RetrievalFrame } from '../../api/buildConstructionStream'
import { GraphNodeViewer } from '../../graphLens/GraphNodeViewer'
import { displayNodeName, hopPredicateCaption, layoutTrail, Trail, RetrievalIntent, RetrievalSourceBeat } from './BuddyRetrievalReplay'

const noPruning = new Set<string>()
const resolve = <T,>(node: T) => node

export default function BuddyLiveRetrieval({ frames: observed, settled = false, firstHopImmediately = false }: {
  frames: readonly RetrievalFrame[]
  settled?: boolean
  firstHopImmediately?: boolean
}) {
  const frames = useMemo(() => {
    type Hop = Extract<RetrievalFrame, {stage: 'hop'}>
    const playable: (Exclude<RetrievalFrame, {stage: 'names' | 'hop'}> | Hop & {
      fromKind?: string; toKind?: string
    })[] = []
    let waveStart = 0
    for (const frame of observed) {
      if (frame.stage === 'names') {
        for (let index = waveStart; index < playable.length; index++) {
          const hop = playable[index]
          if (hop.stage !== 'hop') continue
          playable[index] = {
            ...hop,
            from_label: Object.hasOwn(frame.labels, hop.from_id) ? frame.labels[hop.from_id] : hop.from_label,
            to_label: Object.hasOwn(frame.labels, hop.to_id) ? frame.labels[hop.to_id] : hop.to_label,
            fromKind: frame.kinds && Object.hasOwn(frame.kinds, hop.from_id) ? frame.kinds[hop.from_id] : hop.fromKind,
            toKind: frame.kinds && Object.hasOwn(frame.kinds, hop.to_id) ? frame.kinds[hop.to_id] : hop.toKind,
          }
        }
      } else {
        if (frame.stage === 'native_retrieval') waveStart = playable.length
        playable.push(frame)
      }
    }
    return playable
  }, [observed])
  const [beat, setBeat] = useState(0)
  const reduceMotion = useMemo(() => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false, [])
  const [inspectedId, setInspectedId] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)
  const triggerRef = useRef<SVGGElement>(null)
  const showAll = (settled || reduceMotion) && inspectedId === null
  const firstHop = firstHopImmediately && inspectedId === null ? frames.findIndex(frame => frame.stage === 'hop') : -1
  const index = showAll ? frames.length - 1 : Math.max(beat, firstHop)
  const hasNext = !showAll && index + 1 < frames.length
  useEffect(() => {
    if (!hasNext || inspectedId !== null) return
    const timer = window.setTimeout(() => setBeat(index + 1), 500)
    return () => window.clearTimeout(timer)
  }, [hasNext, index, inspectedId])

  const layout = useMemo(() => layoutTrail(frames.map(frame => frame.stage === 'hop' ? {
    hop: { relationship_id: String(frame.sequence), from_node_id: frame.from_id, to_node_id: frame.to_id,
      predicate: frame.predicate, predicate_direction: frame.predicate_direction },
    result: {
      nodes: [
        { node_id: frame.from_id, label: frame.from_label ?? '', kind: frame.fromKind ?? 'object' },
        { node_id: frame.to_id, label: frame.to_label ?? '', kind: frame.toKind ?? 'object' },
      ],
    },
  } : { result: { nodes: [] } })), [frames])

  const inspected = inspectedId === null ? undefined : layout.objects.get(inspectedId)
  const showNodeDialog = Boolean(inspected)
  useEffect(() => {
    const dialog = dialogRef.current
    if (!showNodeDialog || !dialog) return
    dialog.showModal()
    return () => { if (dialog.open) dialog.close() }
  }, [showNodeDialog])
  const closeNode = () => {
    dialogRef.current?.close()
    setInspectedId(null)
    triggerRef.current?.focus()
  }
  const frame = frames[index]
  if (!frame) return null
  const sample = frame.stage === 'intent' ? undefined : frames.slice(0, index + 1)
    .reverse().find(item => item.stage === 'native_retrieval' || (item.stage === 'hop' && item.neighborhood !== undefined))
  const neighborhood = sample?.stage === 'hop' ? sample.neighborhood ?? undefined : undefined
  return <section className="buddy-retrieval-replay buddy-crawl" data-settled={settled || undefined}
    aria-label={settled ? "Recorded retrieval trail" : "Live retrieval trail"}>
    {layout.objects.size > 0 && frames.slice(0, index + 1).some(item => item.stage === 'hop') && <Trail layout={layout} active={index} resolve={resolve}
      pruned={noPruning} reveal inspectedId={inspectedId} neighborhood={neighborhood}
      inspect={(id, trigger) => { triggerRef.current = trigger; trigger.focus(); setBeat(index); setInspectedId(id) }} />}
    {inspected && <dialog ref={dialogRef} className="buddy-retrieval-replay__node-details"
      aria-label={settled ? "Recorded retrieval node details" : "Live retrieval node details"}
      onCancel={event => { event.preventDefault(); event.stopPropagation(); closeNode() }}
      onKeyDown={event => { if (event.key === 'Escape') event.stopPropagation() }}>
      <GraphNodeViewer dialog label={displayNodeName(inspected.node)}
        controls={<button type="button" autoFocus aria-label="Close node details" onClick={closeNode}>×</button>}>
        <p>Recorded hops involving this node</p>
        <ul>
          {inspected.visits.filter(position => position <= index).map(position => {
            const hop = frames[position]
            if (hop.stage !== 'hop') return null
            const otherId = hop.from_id === inspectedId ? hop.to_id : hop.from_id
            const other = layout.objects.get(otherId)?.node
            const otherLabel = other ? displayNodeName(other) : 'Unnamed object'
            return <li key={hop.sequence}>{hop.from_id === inspectedId ? 'To' : 'From'} {otherLabel}</li>
          })}
        </ul>
      </GraphNodeViewer>
    </dialog>}
    <div role={settled ? undefined : "status"}>
      {frame.stage === 'intent' ? <>
        <p>{settled ? 'How Buddy looked for context' : 'How Buddy will find context'}</p>
        <RetrievalIntent options={frame.options} selected={frame.selected} />
      </> : frame.stage === 'native_retrieval' ? <p>{settled ? 'World Graph search started.' : 'Searching the World Graph…'}</p>
        : frame.stage === 'source' ? <RetrievalSourceBeat {...frame} activity={settled
          ? frame.operation === 'search' ? 'Saved source search started.'
            : frame.label ? `Started reading ${frame.label}` : 'Saved source read started.'
          : undefined}/>
        : frame.stage === 'pruning' ? <>
          <p>Buddy excluded {frame.total} {frame.total === 1 ? 'candidate' : 'candidates'} during relevance review.</p>
          {frame.labels.length > 0 && <ul>{frame.labels.map((label, position) =>
            <li key={position}>{label || 'Unnamed candidate'}</li>)}</ul>}
          {frame.total > frame.labels.length && <p>{frame.total - frame.labels.length} more excluded.</p>}
        </> : <p className="buddy-crawl__active-hop">
          <span>Hop {frames.slice(0, index + 1).filter(item => item.stage === 'hop').length}</span>
          <strong>{displayNodeName({ node_id: frame.from_id, label: frame.from_label ?? '', kind: 'object' })}
            {' → '}{displayNodeName({ node_id: frame.to_id, label: frame.to_label ?? '', kind: 'object' })}</strong>
          {frame.predicate && <span>{hopPredicateCaption(frame.predicate, frame.predicate_direction)}</span>}
        </p>}
    </div>
  </section>
}
