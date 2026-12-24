import { piActionLabel } from './buddyTraceText'
import type { ReactNode } from 'react'
import type { BuddyTraceObservation, BuddyTurnContextTrace } from '../../api/buddyContextTraceTypes'
import { nativeGraphReadActivity, nativeRetrievalActivity, nativeSourceReadActivity } from './nativeRetrievalActivity'

type Call = Extract<BuddyTraceObservation, { kind: 'provider_call' }>
type Failure = Extract<BuddyTraceObservation, { kind: 'failure' }>

const questions: Record<string, string> = {
  domain: 'Domain · What kind of help was requested?',
  requested_work: 'Action · How should Buddy help?',
  source_need: 'Decide whether to look up sources',
  source_scope: 'Choose which sources to use',
  graph_need: 'Decide whether the World Graph is needed',
  operation: 'Choose the next retrieval action',
  selected_handles: 'Choose which candidates to read',
  post_read_plan: 'Decide what to do after reading the sources',
  source_use: 'Decide whether the request needs outside sources',
  page_edit_intent: 'Interpret the requested page edit',
  location_relation: 'Interpret where the edit belongs',
  existing_scope: 'Choose the part of the existing page to use',
  adjudicated_scope: 'Resolve which context applies',
  placement_relation: 'Choose where the text belongs',
  paragraph_scope: 'Decide how much of the paragraph to change',
  scope_qualifier: 'Clarify the scope of the edit',
}

const choices: Record<string, string> = {
  other_creation: 'Other creation',
  source_lookup: 'Look up sources',
  write_current_page: 'Write on the current page',
  require_graph: 'Look up the World Graph',
  select_candidates: 'Read selected candidates',
  discover_more: 'Look for more candidates',
  finish_retrieval: 'Finish retrieval',
}

const actionLabels = {
  opening_validated: 'Buddy validated the opening decision.',
  work_validated: 'Buddy validated the requested work.',
  graph_need_validated: 'Buddy validated whether the Graph was needed.',
  scope_recorded: 'Buddy validated and recorded the request scope for the opening decision.',
  source_prepared: 'Buddy validated the decision and prepared the sources.',
  reply_completed: 'Buddy completed the reply using this result.',
}

const retrievalActions = {
  select_candidates: 'Buddy selected candidates to read.',
  discover_more: 'Buddy chose to look for more candidates.',
  finish_retrieval: 'Buddy ended retrieval.',
}

function asRecord(value: unknown): Record<string, unknown> | undefined {
  return value != null && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : undefined
}

function choiceLabel(choice: string) {
  return Object.hasOwn(choices, choice) ? choices[choice] : choice.replaceAll('_', ' ')
}

function decisionAnswers(text: string) {
  try {
    const payload = asRecord(JSON.parse(text))
    if (typeof payload?.operation === 'string' && Object.hasOwn(choices, payload.operation)) {
      return [{ question: questions.operation, result: choices[payload.operation] }]
    }
    const answers = asRecord(payload?.answers)
    const details: { question: string; result: string }[] = []
    const votes = new Map<string, { total: number; included: number }>()
    const entries = Object.entries(answers ?? {})
    const candidateVotes = entries.some(([key]) => /^candidate_\d+$/.test(key))
    for (const [key, value] of entries) {
      const answer = asRecord(value)
      const selected = answer?.selected
      if (selected === 'include' || selected === 'exclude') {
        const group = /^candidate_\d+$/.test(key) ? 'Judge which retrieval candidates are relevant'
          : /^(anchor|passage|section|ancestor|locator_passage)_/.test(key) ? 'Identify matching page locations'
            : 'Review other offered options'
        const count = votes.get(group) ?? {total: 0, included: 0}
        count.total += 1
        if (selected === 'include') count.included += 1
        votes.set(group, count)
      } else if (typeof selected === 'string' && /^[a-z][a-z_]{0,63}$/.test(selected)) {
        const question = key === 'operation' && candidateVotes ? 'Choose a fallback if no candidates are relevant'
          : Object.hasOwn(questions, key) ? questions[key] : 'Make a recorded decision'
        details.push({ question, result: choiceLabel(selected) })
      } else if (Array.isArray(selected) && selected.every(item => typeof item === 'string')) {
        details.push({ question: Object.hasOwn(questions, key) ? questions[key] : 'Choose from the available options',
          result: `${selected.length} selected` })
      }
    }
    for (const [question, {total, included}] of votes) {
      details.push({question, result: `${included} of ${total} marked for inclusion`})
    }
    return details
  } catch {
    return []
  }
}

function stopText(trace: BuddyTurnContextTrace, failure: Failure) {
  if (failure.code === 'plan_writer_completion_rejected' ||
      (failure.code === 'plan_jev_delivery_failure' && trace.observations.some(event =>
        event.kind === 'failure' && event.code === 'plan_writer_completion_rejected' && event.sequence < failure.sequence))) {
    return 'Buddy could not finalize the writer’s answer. The record does not specify which check failed.'
  }
  if (trace.stop_reason === 'source_preparation_missing' || failure.code === 'build_source_preparation_missing') {
    return 'Buddy checked for the source-preparation record and could not find it. The trace does not explain why the record was missing.'
  }
  if (failure.code === 'build_source_name_missing') return 'Buddy was assembling source context when a retrieved passage was missing its verified source name.'
  if (failure.code === 'build_writer_request_over_budget' || failure.code === 'build_writer_context_over_budget') return 'Buddy checked the writer request and found that it exceeded the available input budget.'
  if (failure.code === 'build_compose_target_unavailable') return 'Buddy could not use the selected page as the writing destination.'
  const checks: Record<string, string> = {
    controller_validation: 'checking a decision',
    controller_prepare: 'preparing a decision request',
    graph_retrieval: 'searching the World Graph',
    source_read: 'reading a source',
    context_build: 'assembling context',
    provider: 'calling a model',
    projection: 'preparing the result',
    delivery: 'delivering the reply',
  }
  const stage = failure.stage ?? failure.phase
  const check = Object.hasOwn(checks, stage) ? checks[stage] : undefined
  return check ? `Buddy stopped while ${check}. The trace does not identify the underlying cause.` : 'The trace recorded a failure without a more specific reason.'
}

export function BuddyTraceTimeline({ trace }: { trace: BuddyTurnContextTrace }) {
  const calls = new Map<string | number, Call>()
  const outcomes = new Map<string | number, Call['outcome']>()
  const responses = new Map<string, string>()
  const decisions = new Map(trace.decision_actions?.map(action => [action.provider_attempt_id, action]))
  const retrieval = new Map(trace.effective_retrieval_selections?.map(action => [action.controller_attempt_id, action]))
  const failed = trace.terminal_status === 'failed' || trace.terminal_status === 'interrupted'
  const stop = failed ? [...trace.observations].reverse().find((event): event is Failure => event.kind === 'failure' && event.phase !== 'trace_capture') : undefined
  const seenSources = new Set<string>()
  const rows: { sequence: number; elapsed: number; heading: string; detail?: ReactNode; stopped?: boolean }[] = []

  for (const event of trace.observations) {
    if (event.kind === 'provider_call') {
      const key = event.provider_attempt_id ?? event.sequence
      if (!calls.has(key)) calls.set(key, event)
      if (event.outcome !== 'unknown' || !outcomes.has(key)) outcomes.set(key, event.outcome)
    } else if (event.kind === 'context_snapshot' && event.stage === 'after') {
      for (const material of event.materials) {
        const [kind, attemptId] = material.item_id.split(':')
        if (['unvalidated-controller-decision', 'unvalidated-native-retrieval-result', 'unvalidated-plan-jev-result'].includes(kind) && attemptId && material.text) responses.set(attemptId, material.text)
      }
    } else if (event === stop) {
      rows.push({ sequence: event.sequence, elapsed: event.elapsed_ms, heading: 'Reply stopped', detail: stopText(trace, event), stopped: true })
    } else if (event.kind === 'pi_action') {
      rows.push({ sequence: event.sequence, elapsed: event.elapsed_ms, heading: piActionLabel(event) })
    } else if (event.kind === 'graph_tool') {
      const counts = event.result.returned_counts
      rows.push({ sequence: event.sequence, elapsed: event.elapsed_ms, heading: 'Look up the World Graph',
        detail: event.result.outcome === 'denied' || event.result.outcome === 'unavailable'
          ? 'The lookup supplied no evidence.'
          : `Found ${counts.nodes} objects, ${counts.relationships} relationships and ${counts.claims} claims.` })
    } else if (event.kind === 'source_passage' || event.kind === 'source_passage_reuse') {
      const source = event.source_name?.trim()
      const key = `${event.kind}:${event.source_artifact_id}:${event.source_revision_id}`
      if (seenSources.has(key)) continue
      seenSources.add(key)
      rows.push({ sequence: event.sequence, elapsed: event.elapsed_ms, heading: event.kind === 'source_passage_reuse' ? 'Reused a saved source passage' : 'Read a saved source',
        detail: source || 'Source name was not captured.' })
    } else if (event.kind === 'context_decision') {
      const label = trace.native_source_read_progress?.length ? null : nativeRetrievalActivity(event)
      if (label) rows.push({ sequence: event.sequence, elapsed: event.elapsed_ms, heading: label })
    }
  }

  for (const [key, call] of calls) {
    const next = trace.observations[call.sequence + 1]
    if (next?.kind === 'pi_action' && ['selected', 'clarify', 'discuss'].includes(next.stage)
        && call.provider === 'typesafe' && call.outcome === 'response_received') continue
    const id = call.provider_attempt_id ?? ''
    const answers = decisionAnswers(responses.get(id) ?? '')
    const action = decisions.get(id)
    const selection = retrieval.get(id)
    const outcome = outcomes.get(key)
    const jev = call.provider === 'typesafe' || /^jev(?:[-.]|$)/i.test(call.model)
    const completed = action?.action === 'reply_completed'
    const result = completed ? 'A response came back and was used in the saved result.'
      : outcome === 'response_received' ? 'The model returned a response.'
      : outcome === 'failed' ? 'The call failed.' : outcome === 'denied' ? 'The call was denied.' : 'No result was captured.'
    const accepted = selection ? selection.operation === 'select_candidates'
      ? `Buddy selected ${selection.selected_count} candidates to read.` : retrievalActions[selection.operation] : action ? actionLabels[action.action] : undefined
    const retainedChoice = action?.choice ? choiceLabel(action.choice) : undefined
    rows.push({ sequence: call.sequence, elapsed: call.elapsed_ms, heading: jev ? 'Ask Jev' : 'Ask the answer writer',
      detail: <>
        {answers.length > 0 ? answers.map((answer, index) => <p key={index}>{answer.question}. <strong>Returned</strong> {answer.result}</p>)
          : retainedChoice ? <p><strong>Accepted</strong> {retainedChoice}</p> : <p>{result}</p>}
        {accepted && (!completed || answers.length > 0 || retainedChoice) && <p>{accepted}</p>}
        {!accepted && (answers.length > 0 || outcome === 'response_received') &&
          <p>The trace does not show Buddy accepting or acting on this result.</p>}
      </>,
    })
  }

  return <div className="buddy-context-trace__summary">
    {rows.length > 0 && <ol aria-label="What happened">{rows.sort((a, b) => a.sequence - b.sequence).map(row =>
      <li key={row.sequence}>
        <span className="buddy-context-trace__time">{(row.elapsed / 1000).toFixed(1)}s</span>
        <div role={row.stopped ? 'alert' : undefined} className={row.stopped ? 'buddy-context-trace__failure' : undefined}>
          <strong>{row.heading}</strong>
          {typeof row.detail === 'string' ? <p>{row.detail}</p> : row.detail}
        </div>
      </li>)}</ol>}
    {failed && !stop && <p role="alert">The reply stopped. The exact step and reason were not captured.</p>}
    {trace.capture_status === 'incomplete' && <p role="note">The capture is partial. Later activity may be missing.</p>}
    {!!trace.native_graph_read_progress?.length && <ul aria-label="Graph read outcomes">
      {trace.native_graph_read_progress.map(read => <li key={read.sequence}>
        {nativeGraphReadActivity(read, trace.terminal_status === null)}
      </li>)}
    </ul>}
    {!!trace.native_source_read_progress?.length && <ul aria-label="Source read outcomes">
      {trace.native_source_read_progress.map(read => <li key={read.sequence}>
        {nativeSourceReadActivity(read, trace.terminal_status === null)}
      </li>)}
    </ul>}
    {rows.length === 0 && !trace.native_graph_read_progress?.length && !trace.native_source_read_progress?.length && !failed
      && <p>No meaningful execution steps were captured.</p>}
  </div>
}
