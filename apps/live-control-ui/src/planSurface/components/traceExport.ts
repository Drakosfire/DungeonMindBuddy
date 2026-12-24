import { apiFetch } from '../../api/liveTransport'
import type { BuddyTurnContextTrace } from '../../api/buddyContextTraceTypes'

export interface CapturedCall {
  provider_attempt_id: string
  provider: string
  model: string
  api_mode: string
  request: string
  response?: string
  omission?: string
  application?: {operation:string; outcome:string; dispatch_ms:number}[]
  phase: string
  start_ms: number
  elapsed_ms: number
  status: number | null
}

export interface TraceExport {
  schema: 'buddy_trace_export_v1'
  trace: BuddyTurnContextTrace
  calls: CapturedCall[]
  prompts: Record<string, string>
  historical_passages: unknown[]
  gaps: string[]
}

export async function loadTraceExport(trace: BuddyTurnContextTrace, signal: AbortSignal) {
  const [world, turn, attempt] = [trace.world_id, trace.turn_id, trace.trace_id].map(encodeURIComponent)
  const bundle = await apiFetch<TraceExport>(
    `/api/live/agent/worlds/${world}/conversation/turns/${turn}/context-trace/${attempt}/export`,
    {signal, cache: 'no-store'})
  if (bundle.schema !== 'buddy_trace_export_v1' ||
      (['world_id','turn_id','conversation_id','trace_id','attempt'] as const)
        .some(key => bundle.trace[key] !== trace[key])) throw new Error('Export binding changed')
  return bundle
}
