import type { BuddyTraceObservation, BuddyTurnContextTrace, BuddyAuthoredTraceEvent } from '../../api/buddyContextTraceTypes'
import { traceCostEstimate } from './traceCostEstimate'

export function traceSnapshotLabel(event: Extract<BuddyTraceObservation, {kind: 'context_snapshot'}>): string {
  return event.snapshot_kind === 'provider_input' ? 'Working context · prepared input'
    : event.snapshot_kind === 'provider_response' ? 'Provider response · unvalidated'
    : event.snapshot_kind === 'validated_answer' ? 'Validated reply · captured context'
    : event.snapshot_kind === 'compaction_input' ? 'Working context · before compaction'
    : event.snapshot_kind === 'compaction_output' ? 'Working context · after compaction'
    : `Working context · ${event.stage} this turn`
}

export function authoredTraceLabel(event:BuddyAuthoredTraceEvent):string {
 switch(event.kind){
  case 'build_authored_references_captured_v1':return 'Graph references · selected, unread';
  case 'build_authored_reference_authorized_v1':return 'Graph reference · read authorized';
  case 'build_authored_reference_read_v1':return event.outcome==='read'?'Graph reference · read':event.outcome==='read_partial'?'Graph reference · partial read':'Graph reference · source gap';
  case 'build_authored_provider_inclusion_v1':return 'Graph references · prepared writer input';
 }
}

export function piActionLabel(event: Extract<BuddyTraceObservation, {kind: 'pi_action'}>): string {
  if (event.tool === 'ask_user') return 'Buddy asked which record to use'
  if (event.tool === 'graph_create_and_connect') {
    switch (event.stage) {
      case 'selected': return 'Jev chose to add and connect an object'
      case 'invoked': return 'Pi requested the object and connection together'
      case 'committed': return 'Graph saved the object and connection together'
      case 'already_exists': return 'The object already exists'
    }
  }
  if (!['graph_add', 'graph_create_and_connect', 'graph_connect'].includes(event.tool)) {
    return {
      unbound: 'Buddy could not identify the target',
      selected: 'Buddy identified the requested change',
      clarify: 'Buddy asked for clarification',
      discuss: 'Buddy discussed the request without making a change',
      invoked: 'Buddy requested the change',
      committed: 'Buddy verified the saved change',
      recovered: 'Buddy verified the earlier save',
      already_exists: 'The requested change was already present',
      unknown: 'Buddy could not verify the result',
      rejected: 'The requested change was declined',
      committed_hidden: 'Buddy verified a save outside the current view',
    }[event.stage]
  }
  const add = event.tool === 'graph_add'
  return {
    unbound: add ? 'Buddy could not verify a new object' : 'Buddy could not verify one exact connection',
    selected: add ? 'Jev chose to add a Graph object' : 'Buddy resolved the directed connection',
    clarify: 'Jev asked for clarification',
    discuss: 'Jev chose discussion without a change',
    invoked: add ? 'Pi requested the object' : 'Pi requested the connection',
    committed: add ? 'Graph saved the object' : 'Graph saved the connection',
    recovered: 'Graph verified the earlier save',
    already_exists: add ? 'The object already exists' : 'The connection already exists',
    unknown: 'Buddy could not verify the Graph result',
    rejected: add ? 'Graph declined the addition' : 'Graph declined the connection',
    committed_hidden: 'Graph confirmed a save outside the current view',
  }[event.stage]
}

function describe(event: BuddyTraceObservation): string {
  switch (event.kind) {
    case 'authored_graph_reference_v1': return `${authoredTraceLabel(event.execution_event)}\n   Recorded APP event: ${event.execution_event.event_id}${'node_id' in event.execution_event?` · ${event.execution_event.node_id}`:''}`;
    case 'pi_action': return `${piActionLabel(event)} · ${event.tool} · ${event.operation_id}${event.node_id ? ' · ' + event.node_id : ''}${event.assertion_id ? ' · ' + event.assertion_id : ''}`
    case 'failure': return `${event.phase === 'trace_capture' ? 'Trace capture incomplete' : 'Execution failed'} · ${event.code}\n   Stage: ${event.stage ?? event.phase}${event.exception_type ? ` · ${event.exception_type}` : ''}${event.diagnostic_id ? `\n   Private diagnostic: ${event.diagnostic_id}` : ''}`
    case 'provider_call': {
      const cost = traceCostEstimate(event)
      return `${event.model} · ${event.outcome}\n   Provider call: ${event.provider_attempt_id ?? 'identity not captured'}${event.duration_ms == null ? '' : `\n   Provider duration: ${(event.duration_ms / 1000).toFixed(2)}s`}${event.input_tokens == null && event.output_tokens == null ? '\n   Actual token usage not captured.' : `\n   Provider-reported usage: ${event.input_tokens ?? 'unavailable'} input · ${event.output_tokens ?? 'unavailable'} output`}${event.input_upper_bound == null ? '' : `\n   Input ceiling: ${event.input_upper_bound} · conservative estimate, not actual usage`}${cost == null ? '' : `\n   Estimated cost: $${cost.toFixed(6)} USD · list rate, not billed cost (input × $0.042/million; output free; rates checked Oct 24, 2026)`}`
    }
    case 'source_passage':
    case 'source_passage_reuse': return `${event.source_name?.trim() || 'Source name unavailable'}${event.line_start == null ? '' : ` · lines ${event.line_start}–${event.line_end}`} · ${event.kind === 'source_passage_reuse' ? 'reused' : event.outcome}`
    case 'graph_tool': return `Explore World graph · ${event.request.operation} · ${event.result.outcome} · coverage ${event.result.coverage_status}`
    case 'prompt_reference': return `Working context · composed input prompt · ${event.model}\n   Captured prompt reference: ${event.evidence_id}`
    case 'context_snapshot': return `${traceSnapshotLabel(event)} · ${event.materials.length} captured material items`
    case 'context_decision': return `Context ${event.action} · ${event.reason_code} · ${event.policy_version}`
  }
}

// Keep headings, quoted instructions and fences inside the speaker's block.
function utterance(value: string | null | undefined, fallback: string) {
  return value == null ? fallback : value.split(/\r\n?|\n/).map(line => `    ${line}`).join('\n')
}

import type { TraceExport } from './traceExport'

/** Preserve the legacy formatter for callers without a resolved bundle. */
export function buddyTraceText(trace: BuddyTurnContextTrace, bundle?: TraceExport): string {
  const failed = trace.terminal_status === 'failed' || trace.terminal_status === 'interrupted'
  const failures = trace.observations.filter(event => event.kind === 'failure' && event.phase !== 'trace_capture')
  // A JSON string avoids Markdown fences in user-authored captured prose closing the record block.
  const { exchange, ...captured } = trace
  const saved = bundle?.trace.exchange?.saved_document
  const record = JSON.stringify(bundle ?? captured, null, 2).split('\n').map(line => `    ${line}`).join('\n')
  return [
    `# ${failed ? 'Reply error report' : 'How Buddy built this reply'}`,
    `World: ${trace.world_id}\nConversation: ${trace.conversation_id}\nTurn: ${trace.turn_id}\nTrace: ${trace.trace_id}\nAttempt: ${trace.attempt}`,
    `Reply status: ${trace.terminal_status ?? 'in progress'}\nCapture status: ${trace.capture_status}${trace.capture_failure_code ? ` · ${trace.capture_failure_code}` : ''}\nStarted: ${trace.started_at}\nClosed: ${trace.closed_at ?? 'not closed'}`,
    ...(failed && !failures.length ? ['The specific cause was not recorded for this attempt.'] : []),
    'Capture completeness is separate from reply success. Historical observations grant no new evidence authority.',
    '## User',
    utterance(exchange?.user_text, 'Original message unavailable.'),
    '## Buddy',
    utterance(trace.terminal_status === 'completed' ? exchange?.assistant_text : null,
      trace.terminal_status === 'completed' ? 'Saved reply unavailable.' : 'No completed reply for this attempt.'),
    ...(bundle?.trace.exchange?.creative_recalls ?? []).flatMap(item => [
      '## Private GM preparation',
      'Writer request · ' + item.provider_attempt_id,
      'The original GM brief was the unique best match with at least two shared terms. Only the current choice was selected from that chat.',
      ...item.origins.map(source => 'Conversation ' + source.conversation + ' · message ' + source.sequence + ' · turn ' + source.turn),
      'Revision · ' + item.decision_sha256,
      'Check creative_reference in the writer input and compare it with the reply. Selection alone cannot establish use or an event in play.',
    ]),
    ...(saved && saved.turn_id === trace.turn_id && bundle?.trace.terminal_status === 'completed' ? [
      'encounter_id' in saved ? '## Saved Combat note' : 'run_id' in saved ? '## Saved Play field' : 'kind' in saved ? '## Saved chat draft' : '## Saved document',
      utterance([saved.change.before ?? 'Created', saved.change.after].join(' → '), ''),
      utterance('encounter_id' in saved ? [saved.encounter_id,saved.participant_id].join(' · ')
        : 'run_id' in saved ? [saved.run_id, saved.scene_id ?? 'Closing reflections'].join(' · ')
        : 'kind' in saved ? saved.producer_turn_id : saved.work_revision_id, ''),
      ...(saved.change.undo ? ['Undone before this export.'] : []),
    ] : []),
    '## Execution timeline',
    'Each recorded observation is listed, including lifecycle and usage updates for the same provider call; do not sum those updates as separate charges.',
    ...trace.observations.map(event => `${event.sequence + 1}. ${(event.elapsed_ms / 1000).toFixed(1)}s · ${describe(event)}`),
    ...(bundle ? [
      '## Provider exchanges',
      ...bundle.gaps.map(gap => utterance(gap, 'Missing evidence')),
      ...bundle.calls.flatMap((call, n) => [
        '### Call ' + (n + 1) + ' · ' + call.model,
        'Request', utterance(call.request, 'Unavailable'),
        'Response', utterance(call.response, call.omission ?? 'Unavailable'),
        ...(call.application ?? []).map(step => 'Buddy · ' + step.operation + ' · ' + step.outcome),
      ]),
    ] : []),
    '## Complete captured record',
    bundle ? 'Private attempt export · buddy_trace_export_v1. Missing evidence is listed in gaps. Private exception diagnostic files are not included.' :
    'This attempt only. Includes recorded payloads and source excerpts. Referenced prompts and historical passages remain references; no additional material was fetched. Private exception diagnostic files are not included.',
    record,
  ].join('\n\n') + '\n'
}
