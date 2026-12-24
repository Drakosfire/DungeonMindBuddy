import {getNativeGraphAccessGeneration, NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT} from '../../api/liveTransport'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import shell from './TraceExplorer.html?raw'
import { loadTraceExport, type TraceExport } from './traceExport'
import type { BuddyTurnContextTrace } from '../../api/buddyContextTraceTypes'
import './TraceExplorer.css'

export function explorerPage(data?: TraceExport | OperationTrace) {
  if (!data) return shell
  // Replace via a function so literal dollar sequences in model output survive.
  const safe = JSON.stringify(data).replaceAll('<', '\\u003c')
  return shell.replace('id="embedded">null</script>', () => 'id="embedded">' + safe + '</script>')
}

function Panel({trace, close}: {trace: BuddyTurnContextTrace | OperationTrace; close: () => void}) {
  const selected = useRef(trace).current
  const dialog = useRef<HTMLDialogElement>(null)
  const [page, setPage] = useState<string>()
  const [error, setError] = useState(false)
  useEffect(() => {
    const node = dialog.current!
    node.showModal()
    return () => node.close()
  }, [])
  useEffect(() => {
    if ("operation" in selected) { setPage(explorerPage(selected)); return }
    const controller = new AbortController()
    loadTraceExport(selected, controller.signal).then(data => {
      if (!controller.signal.aborted) setPage(explorerPage(data))
    }).catch(() => {
      if (!controller.signal.aborted) setError(true)
    })
    return () => controller.abort()
  }, [selected])
  function download() {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([shell], {type:'text/html'}))
    link.download = 'Buddy-trace-explorer.html'
    link.click()
    const url = link.href
    setTimeout(() => URL.revokeObjectURL(url), 30000)
  }
  return createPortal(<dialog ref={dialog} className="trace-explorer" aria-label="Trace explorer"
    onCancel={e => { e.preventDefault(); close() }}>
    <header>
      <button type="button" onClick={download}>Download empty viewer</button>
      <button type="button" aria-label="Close trace explorer" onClick={close}>×</button>
    </header>
    {error && <p role="alert">Saved trace unavailable. You can open a local copy.</p>}
    {page || error ? <iframe title="Private trace" sandbox="allow-scripts" srcDoc={page ?? shell} /> :
      <p role="status">Loading saved evidence…</p>}
  </dialog>,document.body)
}

export function TraceExplorer({trace}: {trace: BuddyTurnContextTrace | OperationTrace}) {
  const [open, setOpen] = useState(false)
  const trigger = useRef<HTMLButtonElement>(null)
  return <>
    <button ref={trigger} type="button" onClick={() => setOpen(true)}>
      {!("operation" in trace) && <svg width="17" height="17" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8">
        <circle cx="10" cy="10" r="6.5"/><path d="m15 15 6 6" />
      </svg>}<span>Explore trace</span></button>
    {open && <Panel key={'operation' in trace ? trace.operation : trace.trace_id} trace={trace} close={() => {
      setOpen(false)
      requestAnimationFrame(() => trigger.current?.focus())
    }} />}
  </>
}


export interface OperationTrace {
  schema: 'buddy_operation_trace_v1'
  world_id: string | null
  operation: string
  outcome: string
  calls: {model: string; phase: string}[]
  gaps: string[]
}

export function operationMarkdown(trace: OperationTrace) {
  const lines = trace.calls.map(c => c.model + ' · ' + c.phase)
  return ['# Buddy · ' + trace.operation, trace.outcome, ...lines, ...trace.gaps,
    'Private · includes uploaded content', JSON.stringify(trace, null, 2).replace(/^/gm,'    ')].join('\n\n')
}

export function OperationDiagnostics({trace}: {trace: OperationTrace}) {
  const [status, setStatus] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(operationMarkdown(trace))
      setStatus('Copied')
    } catch { setStatus('Clipboard unavailable') }
  }
  return <details>
    <summary>Diagnostics</summary>
    <p>Private trace includes uploaded content and model responses.</p>
    <button type="button" onClick={copy}>Copy trace</button>{' '}
    <TraceExplorer trace={trace}/> <span role="status">{status}</span>
  </details>
}

export function useOperationTrace(scope?: string | null) {
  const [record, set] = useState<OperationTrace>()
  const previousScope = useRef(scope)
  const epoch = getNativeGraphAccessGeneration()
  useEffect(() => {
    const clear = () => set(undefined)
    if (previousScope.current !== scope) clear()
    previousScope.current = scope
    window.addEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, clear)
    return () => window.removeEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, clear)
  }, [scope])
  return [record, (next?: OperationTrace) => {
    if (epoch === getNativeGraphAccessGeneration()) set(next)
  }] as const
}
