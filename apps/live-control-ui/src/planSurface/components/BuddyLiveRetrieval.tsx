import { useEffect, useMemo, useState } from 'react'
import type { RetrievalFrame } from '../../api/buildConstructionStream'
import { layoutTrail, Trail, RetrievalIntent, RetrievalSourceBeat } from './BuddyRetrievalReplay'

const noPruning = new Set<string>()
const resolve = <T,>(node: T) => node

export default function BuddyLiveRetrieval({ frames }: { frames: readonly RetrievalFrame[] }) {
  const [index, setIndex] = useState(0)
  const hasNext = index + 1 < frames.length
  useEffect(() => {
    if (!hasNext) return
    const timer = window.setTimeout(() => setIndex(index + 1), 500)
    return () => window.clearTimeout(timer)
  }, [hasNext, index])

  const layout = useMemo(() => layoutTrail(frames.map(frame => frame.stage === 'hop' ? {
    hop: { relationship_id: String(frame.sequence), from_node_id: frame.from_id, to_node_id: frame.to_id },
    result: {
      nodes: [
        { node_id: frame.from_id, label: frame.from_label ?? '', kind: 'object' },
        { node_id: frame.to_id, label: frame.to_label ?? '', kind: 'object' },
      ],
    },
  } : { result: { nodes: [] } })), [frames])

  const frame = frames[index]
  if (!frame) return null
  const sample = frame.stage === 'intent' ? undefined : frames.slice(0, index + 1)
    .reverse().find(item => item.stage === 'native_retrieval' || (item.stage === 'hop' && item.neighborhood !== undefined))
  const neighborhood = sample?.stage === 'hop' ? sample.neighborhood ?? undefined : undefined
  return <section className="buddy-retrieval-replay buddy-crawl" aria-label="Live retrieval trail">
    {layout.objects.size > 0 && frames.slice(0, index + 1).some(item => item.stage === 'hop') && <Trail layout={layout} active={index} wide={false} resolve={resolve}
      pruned={noPruning} reveal inspectedId={null} neighborhood={neighborhood} />}
    <div role="status">
      {frame.stage === 'intent' ? <>
        <p>How Buddy will find context</p>
        <RetrievalIntent options={frame.options} selected={frame.selected} />
      </> : frame.stage === 'native_retrieval' ? <p>Searching the World Graph…</p>
        : frame.stage === 'source' ? <RetrievalSourceBeat {...frame} />
        : frame.stage === 'pruning' ? <>
          <p>Buddy excluded {frame.total} {frame.total === 1 ? 'candidate' : 'candidates'} during relevance review.</p>
          {frame.labels.length > 0 && <ul>{frame.labels.map((label, position) =>
            <li key={position}>{label || 'Unnamed candidate'}</li>)}</ul>}
          {frame.total > frame.labels.length && <p>{frame.total - frame.labels.length} more excluded.</p>}
        </> : <p>Hop {frames.slice(0, index + 1).filter(item => item.stage === 'hop').length}</p>}
    </div>
  </section>
}
