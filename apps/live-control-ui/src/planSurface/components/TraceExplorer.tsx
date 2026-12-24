import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import shell from './TraceExplorer.html?raw'
import { loadTraceExport, type TraceExport } from './traceExport'
import type { BuddyTurnContextTrace } from '../../api/buddyContextTraceTypes'
import './TraceExplorer.css'

export function explorerPage(data?: TraceExport) {
  if (!data) return shell
  // Replace via a function so literal dollar sequences in model output survive.
  const safe = JSON.stringify(data).replaceAll('<', '\\u003c')
  return shell.replace('id="embedded">null</script>', () => 'id="embedded">' + safe + '</script>')
}

function Panel({trace, close}: {trace: BuddyTurnContextTrace; close: () => void}) {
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

export function TraceExplorer({trace}: {trace: BuddyTurnContextTrace}) {
  const [open, setOpen] = useState(false)
  const trigger = useRef<HTMLButtonElement>(null)
  return <>
    <button ref={trigger} type="button" onClick={() => setOpen(true)}>Explore trace</button>
    {open && <Panel key={trace.trace_id} trace={trace} close={() => {
      setOpen(false)
      requestAnimationFrame(() => trigger.current?.focus())
    }} />}
  </>
}

