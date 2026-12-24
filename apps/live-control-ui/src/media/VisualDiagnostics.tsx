import {useEffect, useRef, useState} from 'react'
import {authenticatedApiFetch, getNativeGraphAccessGeneration, NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT} from '../api/liveTransport'
import {OperationDiagnostics, type OperationTrace} from '../planSurface/components/TraceExplorer'

type VisualReport = {
  state: string
  attempts: number
  records: {attempt: number; trace: OperationTrace}[]
}

export function VisualDiagnostics({assetId}: {assetId: string}) {
  const [report, show] = useState<VisualReport>()
  const [message, setMessage] = useState('')
  const pending = useRef<AbortController | null>(null)
  function reset() {
    pending.current?.abort()
    pending.current = null
    show(undefined)
    setMessage('')
  }
  useEffect(() => {
    window.addEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, reset)
    return () => {
      window.removeEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, reset)
      pending.current?.abort()
    }
  }, [assetId])
  async function load() {
    reset()
    const epoch = getNativeGraphAccessGeneration()
    const controller = new AbortController()
    pending.current = controller
    setMessage('Loading visual reading…')
    const current = () => !controller.signal.aborted && epoch === getNativeGraphAccessGeneration()
    try {
      const {response} = await authenticatedApiFetch(
        '/api/live/media/images/'+encodeURIComponent(assetId)+'/metadata?visual_trace=true',
        {cache:'no-store', signal:controller.signal},
      )
      const body = await response.json()
      if (!current()) return
      if (!response.ok || body.asset_id !== assetId || !Array.isArray(body.visual?.records)
        || !body.visual.records.every(({trace}: {trace: OperationTrace}) =>
          trace?.schema === 'buddy_operation_trace_v1' && trace.operation === 'Visual reading · '+assetId)) throw Error()
      show(body.visual)
      setMessage('')
    } catch {
      if (current()) setMessage('Visual reading unavailable.')
    }
  }
  return <details onToggle={event => { if (event.target !== event.currentTarget) return; if (event.currentTarget.open) void load(); else reset() }}>
    <summary>Visual reading trace</summary>
    {message && <p role="status">{message}</p>}
    {report && <>
      <p>{report.state} · {report.records.length} of {report.attempts} attempts captured</p>
      {report.records.map(({attempt,trace}) => <section key={attempt}>
        <strong>Attempt {attempt}</strong>
        <OperationDiagnostics trace={trace}/>
      </section>)}
      {['pending','running'].includes(report.state) && <button type="button" onClick={load}>Refresh</button>}
    </>}
  </details>
}
