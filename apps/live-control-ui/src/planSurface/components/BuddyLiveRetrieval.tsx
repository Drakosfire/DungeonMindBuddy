import { useEffect, useMemo, useState } from 'react'
import type { RetrievalFrame } from '../../api/buildConstructionStream'
import { layoutTrail, Trail } from './BuddyRetrievalReplay'

const intentLabels: Record<string, string> = {
  anchored: 'Use the current material',
  source_lookup: 'Look up World sources',
  uncertain: 'The source need is unclear',
}
const intentLabel = (option: string) => intentLabels[option] ?? 'Other recorded option'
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
  } : { result: { nodes: [] } }), 6), [frames])

  const frame = frames[index]
  if (!frame) return null
  return <section className="buddy-retrieval-replay" aria-label="Live retrieval trail">
    {frame.stage === 'hop' && <Trail layout={layout} active={index} wide={false} resolve={resolve}
      pruned={noPruning} reveal inspectedId={null} />}
    <div role="status">
      {frame.stage === 'intent' ? <>
        <p>How Buddy will find context</p>
        <ul>{frame.options.map(option => <li key={option}>
          {intentLabel(option)}{option === frame.selected && <strong> · Selected</strong>}
        </li>)}</ul>
      </> : frame.stage === 'native_retrieval' ? <p>Searching the World Graph…</p>
        : <p>Hop {frames.slice(0, index + 1).filter(item => item.stage === 'hop').length}</p>}
    </div>
  </section>
}
