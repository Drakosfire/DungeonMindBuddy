import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { BuddyContextTrace, type BuddyTurnContextTrace } from './BuddyContextTrace'
import { ConversationReplyDetails, TraceTabContext } from './ConversationReplyDetails'
import {buddyTraceText} from './buddyTraceText'
import type { BuddyTraceGraphResult, BuddyTraceSourcePassage } from '../../api/buddyContextTraceTypes'

function trace(observations: BuddyTurnContextTrace['observations']): BuddyTurnContextTrace {
  return { schema: 'dmb_turn_context_trace_v1', trace_id: 'trace', world_id: 'world',
    conversation_id: 'conversation', turn_id: 'turn', attempt: 1,
    started_at: '2026-10-13T00:00:00Z', closed_at: '2026-10-13T00:00:01Z',
    execution_start_sequence: 0, terminal_status: 'completed', capture_status: 'complete', capture_failure_code: null, observations }
}

function passage(text: string): BuddyTraceSourcePassage {
  return {kind:'source_passage', sequence:0, elapsed_ms:2, source_read_event_id:'read-event', read_call_id:'call',
    world_id:'world', graph_revision:'rev', source_read_id:'read', anchor_id:'anchor', evidence_ref_id:'evidence',
    source_artifact_id:'artifact:opaque', source_name:'Session source', source_revision_id:'source-rev', line_start:1, line_end:2,
    outcome:'enough', returned_chars:text.length, content_sha256:'a'.repeat(64), text}
}
const emptyResult: BuddyTraceGraphResult = {outcome:'denied', graph_revision:'rev', coverage_status:'incomplete', projection_status:'complete',
  nodes:[], relationship_ids:[], claim_ids:[], evidence_ref_ids:[], returned_counts:{nodes:0, relationships:0, claims:0, evidence_refs:0},
  total_counts:{nodes:0, relationships:0, claims:0, evidence_refs:0}, omission_codes:[]}

describe('Buddy context trace', () => {
  it('does not invent a Graph connection for other registered actions', () => {
    const saved = trace([{kind: 'pi_action', tool: 'example_action', stage: 'recovered',
      operation_id: 'original', sequence: 0, elapsed_ms: 4}])
    render(<BuddyContextTrace ownerActive={false} trace={saved} />)
    expect(screen.getAllByText('Buddy verified the earlier save').length).toBeGreaterThan(0)
    expect(buddyTraceText(saved)).not.toContain('Graph')
  })

  it('describes the bound connection without inventing a new Jev decision', () => {
    const bound = trace([{ kind: 'pi_action', tool: 'graph_connect', stage: 'selected',
      operation_id: 'original', sequence: 0, elapsed_ms: 4 }])
    render(<BuddyContextTrace ownerActive={false} trace={bound} />)
    expect(screen.getAllByText('Buddy resolved the directed connection').length).toBeGreaterThan(0)
    expect(buddyTraceText(bound)).not.toContain('Jev chose')
  })

  it('reports both records of an atomic save', () => {
    const saved = trace([{ kind: 'pi_action', tool: 'graph_create_and_connect', stage: 'committed',
      operation_id: 'original', node_id: 'new-node', assertion_id: 'edge', sequence: 0, elapsed_ms: 4 }])
    render(<BuddyContextTrace ownerActive={false} trace={saved} />)
    expect(screen.getAllByText('Graph saved the object and connection together').length).toBeGreaterThan(0)
    expect(buddyTraceText(saved)).toContain('graph_create_and_connect · original · new-node · edge')
  })

  it('reports a standalone save without claiming a connection', () => {
    const added = trace([{ kind: 'pi_action', tool: 'graph_add', stage: 'committed',
      operation_id: 'original', node_id: 'new-node', sequence: 0, elapsed_ms: 4 }])
    render(<BuddyContextTrace ownerActive={false} trace={added} />)
    expect(screen.getAllByText('Graph saved the object').length).toBeGreaterThan(0)
    expect(buddyTraceText(added)).toContain('graph_add · original · new-node')
    expect(buddyTraceText(added)).not.toContain('connection')
  })

  it('shows receipt recovery without implying a second invocation', () => {
    const recovered = trace([{ kind: 'pi_action', tool: 'graph_connect', stage: 'recovered',
      operation_id: 'original', assertion_id: 'edge', sequence: 0, elapsed_ms: 4 }])
    render(<BuddyContextTrace ownerActive={false} trace={recovered} />)
    expect(screen.getAllByText('Graph verified the earlier save').length).toBeGreaterThan(0)
    expect(buddyTraceText(recovered)).toContain('graph_connect · original · edge')
    expect(buddyTraceText(recovered)).not.toContain('Pi requested the connection')
  })

  it('distinguishes writer evidence from other captured excerpts in reply Details', () => {
    const writer = passage('Excerpt sent to the writer.')
    const retrieved = { ...passage('Another excerpt.'), sequence: 1, source_name: 'Other recap' }
    render(<BuddyContextTrace ownerActive={false} replyDetails trace={{
      ...trace([writer, retrieved]), writer_evidence_sequences: [0],
    }} />)
    const section = screen.getByRole('region', { name: 'Sent to the answer writer' })
    expect(within(section).getByText('Session source')).toBeVisible()
    expect(within(section).queryByText('Other recap')).not.toBeInTheDocument()
    expect(screen.getByText('Other excerpts recorded during retrieval')).toBeVisible()
  })

  it('keeps missing capture and failed replies readable without exposing failure identifiers', () => {
    render(<BuddyContextTrace ownerActive={false} replyDetails trace={{
      ...trace([{ kind: 'failure', sequence: 0, elapsed_ms: 1, phase: 'provider', code: 'private_failure_code' }]),
      terminal_status: 'failed', capture_status: 'incomplete', capture_failure_code: 'capture_gap',
    }} />)
    const overview = screen.getByRole('region', { name: 'Recorded retrieval evidence' })
    expect(within(overview).getByText('Some activity is missing from this trace.')).toBeVisible()
    expect(screen.queryByText('This trace does not identify evidence sent to the answer writer.')).not.toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Buddy stopped while calling a model.')
    for (const code of screen.getAllByText('private_failure_code')) expect(code).not.toBeVisible()
  })

  it('describes structural history retention without inventing a semantic relevance decision', () => {
    render(<BuddyContextTrace ownerActive={true} trace={trace([{kind:'context_decision', sequence:0, elapsed_ms:1,
      action:'retained', item_ids:['message:1'], reason_code:'question_relevance', policy_version:'conversation_routes_v1'}])} />)
    expect(screen.getByText('Visible conversation history retained for follow-ups.')).toBeInTheDocument()
    expect(screen.queryByText('Relevant to this question')).not.toBeInTheDocument()
  })
  it('distinguishes a capture gap from a failed agent execution', () => {
    render(<BuddyContextTrace ownerActive={true} trace={trace([{kind:'failure', sequence:0, elapsed_ms:1,
      phase:'trace_capture', code:'recap_context_capture_unavailable'}])} />)
    expect(screen.getByText('Trace capture incomplete')).toBeInTheDocument()
    expect(screen.queryByText('Execution failed')).not.toBeInTheDocument()
  })
  it('labels absent historical evidence honestly', () => {
    render(<BuddyContextTrace ownerActive={true} trace={null} />)
    expect(screen.getByText('No execution trace was captured for this turn.')).toBeInTheDocument()
  })
  it('labels current reuse separately and preserves original read provenance', () => {
    const reused = { ...passage('A retained exact passage.'), kind: 'source_passage_reuse' as const,
      origin_turn_id: 'original-turn', origin_attempt: 1, origin_read_event_id: 'original-read', origin_provider_attempt_id: 'original-provider' }
    render(<BuddyContextTrace ownerActive={true} trace={trace([reused])} />)
    expect(screen.getByText(/Session source.*reused/)).toBeInTheDocument()
    expect(screen.getByText('Exact retained passage admitted for reuse in this attempt. Original read provenance is preserved.')).toBeInTheDocument()
    expect(screen.queryByText('Exact passage read during this attempt. Historical observation; it does not grant new evidence authority.')).not.toBeInTheDocument()
    expect(screen.getByText(/original-turn/)).toBeInTheDocument()
  })
  it('distinguishes estimates from actual model usage', () => {
    render(<BuddyContextTrace ownerActive={true} trace={trace([{kind:'provider_call', sequence:0, elapsed_ms:0,
      provider:'openai-api', model:'model', outcome:'authorized', input_upper_bound:67797,
      input_estimator:'upper_bound'}])} />)
    expect(screen.getByText(/conservative estimate, not actual token usage/)).toBeInTheDocument()
    expect(screen.getByText(/Actual token usage was not captured/)).toBeInTheDocument()
    expect(screen.queryByText(/Provider-reported usage/)).not.toBeInTheDocument()
  })
  it('identifies actual usage by provider call and displays measured duration', () => {
    render(<BuddyContextTrace ownerActive={false} trace={trace([{kind:'provider_call', sequence:0, elapsed_ms:64000,
      provider_attempt_id:'exact-call-id', provider:'openai-api', model:'same-model', outcome:'response_received',
      input_tokens:42, output_tokens:7, duration_ms:1234}])} />)
    expect(screen.getByText('Provider call exact-call-id')).toBeInTheDocument()
    expect(screen.getByText('Provider duration: 1.23s')).toBeInTheDocument()
    expect(screen.getByText('Provider-reported usage: 42 input · 7 output')).toBeInTheDocument()
    expect(screen.queryByText(/Input ceiling/)).not.toBeInTheDocument()
  })
  it('keeps a retained route distinct from context prose', () => {
    render(<BuddyContextTrace ownerActive={true} trace={trace([{kind:'context_snapshot', stage:'after', sequence:0,
      elapsed_ms:1, materials:[{item_id:'source', state:'retrieval_route', role:'source', source_reads:[],
        route:{route_id:'source', world_id:'world', graph_revision:'rev', anchor_id:'anchor'}}]}])} />)
    fireEvent.click(screen.getByText('Working context · after this turn'))
    expect(screen.getByText('Captured material')).toBeInTheDocument()
    expect(screen.getByText('Available through retained routes')).toBeInTheDocument()
    expect(screen.getByText(/passage is not currently present/)).toBeInTheDocument()
  })
  it('identifies denied graph queries as non-evidence', () => {
    render(<BuddyContextTrace ownerActive={true} trace={trace([{kind:'graph_tool', sequence:0, elapsed_ms:2,
      tool_name:'expand_graph_retrieval', request:{operation:'search', query_text:'Mirathorn', seed_node_ids:[]},
      execution_event_id:'event', request_arguments_sha256:'a'.repeat(64), result_packet_sha256:'b'.repeat(64), scope_mode:'world', campaign_id:null, revision_pin:'rev', result:emptyResult}])} />)
    fireEvent.click(screen.getByText('Explore World graph · search'))
    fireEvent.click(screen.getByText('Captured result'))
    expect(screen.getByText(/This result supplies no admitted evidence/)).toBeInTheDocument()
    expect(screen.getByText('Search: Mirathorn')).toBeInTheDocument()
  })
  it('opens complete admitted passages as readable prose', () => {
    const text='Mirathorn source passage. '.repeat(300)
    render(<BuddyContextTrace ownerActive={true} trace={trace([passage(text)])} />)
    fireEvent.click(screen.getByText('Session source · lines 1–2 · enough'))
    expect(screen.getByText(text.trim()).tagName).toBe('BLOCKQUOTE')
    expect(screen.getByText(/Historical observation/)).toBeInTheDocument()
  })
  it('shows incomplete capture separately from a completed turn', () => {
    render(<BuddyContextTrace ownerActive={true} trace={{...trace([]), capture_status:'incomplete', capture_failure_code:'trace_cap_exceeded'}} />)
    expect(screen.getByRole('note')).toHaveTextContent('The capture is partial')
    expect(screen.getByText('Incomplete capture')).toBeInTheDocument()
  })
  it('distinguishes limited trace projection from retrieval coverage', () => {
    render(<BuddyContextTrace ownerActive={true} trace={trace([{kind:'graph_tool', sequence:0, elapsed_ms:2,
      tool_name:'expand_graph_retrieval', request:{operation:'neighborhood', seed_node_ids:['city'], depth:2},
      execution_event_id:'event', request_arguments_sha256:'a'.repeat(64), result_packet_sha256:'b'.repeat(64), scope_mode:'world', campaign_id:null, revision_pin:'rev',
      result:{...emptyResult, outcome:'partial', projection_status:'limited', nodes:[{node_id:'city', label:'Mirathorn', kind:'location'}],
        returned_counts:{...emptyResult.returned_counts, nodes:1}, total_counts:{...emptyResult.total_counts, nodes:4}, omission_codes:['trace_node_limit']}}])} />)
    fireEvent.click(screen.getByText('Explore World graph · neighborhood'))
    expect(screen.getByText(/Graph coverage: incomplete/)).toBeInTheDocument()
    expect(screen.getByRole('note')).toHaveTextContent('trace_node_limit')
    expect(screen.getByRole('note')).toHaveTextContent('4 nodes')
    expect(screen.getByText('Mirathorn · location')).toBeInTheDocument()
  })
  it('identifies a missing captured source snapshot in model context', () => {
    render(<BuddyContextTrace ownerActive={true} trace={trace([{kind:'context_snapshot', stage:'before', sequence:0, elapsed_ms:0,
      materials:[{item_id:'source', state:'model_context', role:'source', source_read_event_id:'missing', source_reads:[]}]}])} />)
    fireEvent.click(screen.getByText('Working context · before this turn'))
    fireEvent.click(screen.getByText('source · source'))
    expect(screen.getByText('Referenced source passage was not captured in this attempt.')).toBeInTheDocument()
  })
  it.each(['matching', 'wrong digest', 'future passage'])('binds context source material to an exact earlier capture: %s', (mode) => {
    const captured = passage('Actual captured passage')
    const snapshot = {kind:'context_snapshot' as const, stage:'after' as const, sequence:1, elapsed_ms:3,
      materials:[{item_id:'selected-source', state:'model_context' as const, role:'source' as const, source_read_event_id:'read-event',
        source_reads:[{source_read_id:'read', content_sha256:mode === 'wrong digest' ? 'b'.repeat(64) : captured.content_sha256}]}]}
    if (mode === 'future passage') captured.sequence = 2
    render(<BuddyContextTrace ownerActive={true} trace={trace([captured, snapshot])} />)
    fireEvent.click(screen.getByText('Working context · after this turn'))
    const context = screen.getByText('source · selected-source').closest('details')!
    fireEvent.click(screen.getByText('source · selected-source'))
    if (mode === 'matching') {
      expect(context.textContent).toContain('Actual captured passage')
    } else {
      expect(context.textContent).toContain('Referenced source passage was not captured')
      expect(context.textContent).not.toContain('Actual captured passage')
    }
  })
})

 it('names an unavailable source honestly without using its artifact ID as the title',()=>{
   const row=passage('Exact source text');delete row.source_name;
   render(<BuddyContextTrace ownerActive={true} trace={trace([row])}/>);
   const summary=screen.getByText('Source name unavailable · lines 1–2 · enough');
   expect(summary).not.toHaveTextContent('artifact:opaque');
   fireEvent.click(summary);fireEvent.click(screen.getByText('Pinned source reference'));
   expect(screen.getByText(/"source_artifact": "artifact:opaque"/)).toBeInTheDocument();
 });

describe('provider response reconciliation', () => {
  const response = (sequence: number, fields = {}) => ({kind:'provider_call' as const, sequence, elapsed_ms:sequence * 1000,
    provider_attempt_id:'call-a', provider:'openai-api', model:'writer', outcome:'response_received' as const, ...fields})
  it('enriches the original response with late measured usage without moving it after intervening work', () => {
    render(<BuddyContextTrace ownerActive={false} trace={trace([
      response(0), {kind:'failure',sequence:1,elapsed_ms:1000,phase:'delivery',code:'interrupted'},
      response(2,{input_tokens:0,output_tokens:7,duration_ms:1234}),
    ])} />)
    expect(screen.getAllByText('response_received')).toHaveLength(1)
    expect(screen.getByText('Provider-reported usage: 0 input · 7 output')).toBeInTheDocument()
    expect(screen.queryByText('Actual token usage was not captured for this observation.')).not.toBeInTheDocument()
    expect(screen.getByText('Same provider call · usage updated at 2.0s')).toBeInTheDocument()
    const rows=within(screen.getByRole('list', {name:'Recorded activity'})).getAllByRole('listitem')
    expect(rows[0]).toHaveTextContent('Provider duration: 1.23s')
    expect(rows[1]).toHaveTextContent('Execution failed')
    fireEvent.click(screen.getByText('Call lifecycle and usage updates'))
    expect(screen.getByText(/"sequence": 2/)).toBeInTheDocument()
  })
  it.each([
    {provider_attempt_id:'call-b'}, {provider_attempt_id:null}, {model:'other-writer'}, {provider:'other-provider'},
    {outcome:'failed'}, {input_tokens:43}, {duration_ms:999},
  ])('keeps distinct, unidentified, conflicting or different lifecycle observations separate: %j', fields => {
    render(<BuddyContextTrace ownerActive={false} trace={trace([
      response(0,{input_tokens:42,duration_ms:1234}), response(1,fields),
    ])} />)
    expect(within(screen.getByRole('list', {name:'Recorded activity'})).getAllByRole('listitem')).toHaveLength(2)
    expect(screen.queryByText('Call lifecycle and usage updates')).not.toBeInTheDocument()
  })
  it('preserves authorization separately and does not double count repeated usage', () => {
    render(<BuddyContextTrace ownerActive={false} trace={trace([
      {...response(0),outcome:'authorized'}, response(1), response(2,{input_tokens:42}),response(3,{input_tokens:42}),
    ])} />)
    expect(within(screen.getByRole('list', {name:'Recorded activity'})).getAllByRole('listitem')).toHaveLength(2)
    expect(screen.getByText('authorized')).toBeInTheDocument()
    expect(screen.getAllByText('response_received')).toHaveLength(1)
    expect(screen.getByText('Provider-reported usage: 42 input · output unavailable')).toBeInTheDocument()
  })
})

it('calls out material additions, removals and changes without treating routes as prompt prose', () => {
  const item=(item_id:string,text:string)=>({item_id,text,state:'model_context' as const,role:'user' as const,source_reads:[]})
  render(<BuddyContextTrace ownerActive={false} trace={trace([
    {kind:'context_snapshot',stage:'before',snapshot_kind:'compaction_input',comparison_id:'pair',sequence:0,elapsed_ms:0,materials:[item('old','Old'),item('same','Before')]},
    {kind:'context_snapshot',stage:'after',snapshot_kind:'compaction_output',comparison_id:'pair',sequence:1,elapsed_ms:1,materials:[item('same','After'),item('new','New')]},
  ])} />)
  fireEvent.click(screen.getByText('Working context · after compaction'))
  expect(screen.getByLabelText('Context changes')).toHaveTextContent('Removed · old')
  expect(screen.getByLabelText('Context changes')).toHaveTextContent('Changed · same')
  expect(screen.getByLabelText('Context changes')).toHaveTextContent('Added · new')
})
it('shows a small list-rate cost and never prices unknown models as free', () => {
  render(<BuddyContextTrace ownerActive={false} trace={trace([
    {kind:'provider_call',sequence:0,elapsed_ms:0,provider:'typesafe',model:'jev-1.14.0',outcome:'response_received',input_tokens:6689,output_tokens:88},
    {kind:'provider_call',sequence:1,elapsed_ms:1,provider:'other',model:'unknown',outcome:'response_received',input_tokens:2,output_tokens:3},
  ])} />)
  expect(screen.getByText(/Estimated cost: \$0.000281 USD/)).toBeInTheDocument()
  expect(screen.getByText(/Estimated cost unavailable/)).toBeInTheDocument()
})

it('opens an honest error report for a historical interruption without a cause', () => {
  render(<BuddyContextTrace ownerActive={false} trace={{...trace([]), terminal_status:'interrupted'}} />)
  expect(screen.getByText('Reply error report')).toBeInTheDocument()
  expect(screen.getByRole('alert')).toHaveTextContent('The exact step and reason were not captured')
  expect(screen.getByText('Execution timeline').closest('details')).toHaveAttribute('open')
})

it('leads with safe durable exception metadata without pretending capture is success', () => {
  render(<BuddyContextTrace ownerActive={false} trace={{...trace([{kind:'failure', sequence:0, elapsed_ms:23000,
    code:'build_execution_exception', phase:'delivery', stage:'controller_prepare', exception_type:'RuntimeError',
    cause_type:'ValueError', diagnostic_id:'private-diagnostic-id', diagnostic_sha256:'a'.repeat(64)}]), terminal_status:'interrupted'}} />)
  expect(screen.getByRole('alert')).toHaveTextContent('preparing a decision request')
  expect(screen.getByRole('alert')).not.toHaveTextContent('private-diagnostic-id')
  expect(screen.getByText('private-diagnostic-id')).toBeInTheDocument()
  expect(screen.queryByText('How Buddy built this reply')).not.toBeInTheDocument()
})

it('explains the reproduced source-name failure using a fixed public description', () => {
  render(<BuddyContextTrace ownerActive={false} trace={{...trace([{kind:'failure', sequence:0, elapsed_ms:23000,
    code:'build_source_name_missing', phase:'delivery', stage:'context_acquisition', exception_type:'ValueError',
    cause_type:'ValueError', diagnostic_id:'private-diagnostic-id', diagnostic_sha256:'a'.repeat(64)}]), terminal_status:'interrupted'}} />)
  expect(screen.getByRole('alert')).toHaveTextContent('a retrieved passage was missing its verified source name.')
})


import * as exportApi from './traceExport'
describe('copy captured trace', () => {
  function stubExport(t: BuddyTurnContextTrace) {
    const bundle: exportApi.TraceExport = {schema:'buddy_trace_export_v1',trace:t,
      calls:[{model:'writer',provider:'openai',provider_attempt_id:'a',api_mode:'responses',
        request:'{"history":"prior"}',response:'{"reply":"complete"}',phase:'complete',
        status:200,start_ms:10,elapsed_ms:50}],prompts:{},historical_passages:[],gaps:[]}
    vi.spyOn(exportApi,'loadTraceExport').mockResolvedValue(bundle)
    return bundle
  }
  it('copies the selected attempt and complete record independently of timeline disclosure', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    try {
      const captured = {...trace([passage('A source excerpt with ``` fences.'),
        {kind:'failure' as const,sequence:1,elapsed_ms:23700,phase:'delivery',code:'build_source_name_missing',stage:'context_acquisition'}]), terminal_status:'interrupted' as const, attempt:2}
      const bundle = stubExport(captured)
      render(<BuddyContextTrace ownerActive={false} trace={captured} />)
      expect(screen.getByText('Execution timeline').closest('details')).toHaveAttribute('open')
      fireEvent.click(screen.getByText('Diagnostics', {selector: 'summary'}))
      fireEvent.click(screen.getByRole('button', {name:'Copy trace',exact:true}))
      await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Trace copied.'))
      const copied = writeText.mock.calls[0][0] as string
      expect(copied).toContain('Attempt: 2')
      expect(copied).toContain('Reply status: interrupted')
      expect(copied).toContain('23.7s · Execution failed · build_source_name_missing')
      expect(copied).toContain('Stage: context_acquisition')
      const record = copied.split('Private exception diagnostic files are not included.\n\n')[1]
      expect(JSON.parse(record.split('\n').map(line => line.slice(4)).join('\n'))).toEqual(bundle)
      expect(copied).toContain('{"history":"prior"}')
      expect(copied).toContain('{"reply":"complete"}')
      expect(copied).not.toContain('Message DungeonBuddy')
      expect(copied).not.toContain('Refresh trace')
    } finally { vi.unstubAllGlobals(); vi.restoreAllMocks() }
  })
  it('reports clipboard rejection and allows another click', async () => {
    stubExport(trace([]))
    const writeText = vi.fn().mockRejectedValueOnce(new Error('denied')).mockResolvedValueOnce(undefined)
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    try {
      render(<BuddyContextTrace ownerActive={false} trace={trace([])} />)
      fireEvent.click(screen.getByText('Diagnostics', {selector: 'summary'}))
      fireEvent.click(screen.getByRole('button', {name:'Copy trace',exact:true}))
      await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Couldn’t copy'))
      expect(screen.queryByText('Trace copied.')).not.toBeInTheDocument()
      fireEvent.click(screen.getByText('Diagnostics', {selector: 'summary'}))
      fireEvent.click(screen.getByRole('button', {name:'Copy trace',exact:true}))
      await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Trace copied.'))
    } finally { vi.unstubAllGlobals(); vi.restoreAllMocks() }
  })
})

it('never infers question or source removal from a response-only snapshot', () => {
  render(<BuddyContextTrace ownerActive={false} trace={trace([
    {kind:'context_snapshot',snapshot_kind:'provider_input',stage:'before',sequence:0,elapsed_ms:0,
      materials:[{item_id:'current-question',state:'model_context',role:'user',text:'Read Edge.'}]},
    {kind:'context_snapshot',snapshot_kind:'provider_response',stage:'after',sequence:1,elapsed_ms:1,
      materials:[{item_id:'unvalidated-answer',state:'model_context',role:'assistant',text:'Returned plan'}]},
  ])} />)
  fireEvent.click(screen.getByText('Provider response · unvalidated'))
  expect(screen.queryByLabelText('Context changes')).not.toBeInTheDocument()
  expect(screen.getByText(/not an inventory of what the provider received/)).toBeInTheDocument()
  expect(screen.getByRole('heading',{name:'Returned response'})).toBeInTheDocument()
  fireEvent.click(screen.getByText('assistant · unvalidated-answer'))
  expect(screen.getByText('Returned plan')).toBeInTheDocument()
})
it('compares successive prepared inputs across an interleaved response', () => {
  render(<BuddyContextTrace ownerActive={false} trace={trace([
    {kind:'context_snapshot',snapshot_kind:'provider_input',stage:'before',sequence:0,elapsed_ms:0,
      materials:[{item_id:'question',state:'model_context',role:'user',text:'Same question'}]},
    {kind:'context_snapshot',snapshot_kind:'provider_response',stage:'after',sequence:1,elapsed_ms:1,
      materials:[{item_id:'response',state:'model_context',role:'assistant',text:'Decision'}]},
    {kind:'context_snapshot',snapshot_kind:'provider_input',stage:'before',sequence:2,elapsed_ms:2,
      materials:[{item_id:'question',state:'model_context',role:'user',text:'Same question'},
        {item_id:'source',state:'model_context',role:'source',text:'New passage'}]},
  ])} />)
  fireEvent.click(screen.getAllByText('Working context · prepared input')[1])
  expect(screen.getByLabelText('Context changes')).toHaveTextContent('Added · source')
  expect(screen.getByLabelText('Context changes')).not.toHaveTextContent('response')
  expect(screen.getByLabelText('Context changes')).not.toHaveTextContent('Removed')
})
it('retains untyped historical inventories without inventing comparisons', () => {
  render(<BuddyContextTrace ownerActive={false} trace={trace([
    {kind:'context_snapshot',stage:'before',sequence:0,elapsed_ms:0,materials:[]},
    {kind:'context_snapshot',stage:'after',sequence:1,elapsed_ms:1,materials:[]},
  ])} />)
  fireEvent.click(screen.getByText('Working context · after this turn'))
  expect(screen.getAllByText(/historical snapshot did not record its purpose/)).toHaveLength(2)
  expect(screen.queryByLabelText('Context changes')).not.toBeInTheDocument()
})
it('does not compare unrelated compaction pairs', () => {
  render(<BuddyContextTrace ownerActive={false} trace={trace([
    {kind:'context_snapshot',snapshot_kind:'compaction_input',comparison_id:'one',stage:'before',sequence:0,elapsed_ms:0,materials:[]},
    {kind:'context_snapshot',snapshot_kind:'compaction_output',comparison_id:'two',stage:'after',sequence:1,elapsed_ms:1,materials:[]},
  ])} />)
  fireEvent.click(screen.getByText('Working context · after compaction'))
  expect(screen.queryByLabelText('Context changes')).not.toBeInTheDocument()
})

it('copies response meaning without relabeling it as an input inventory', () => {
  expect(buddyTraceText(trace([{kind:'context_snapshot',snapshot_kind:'provider_response',stage:'after',sequence:0,elapsed_ms:0,materials:[]}]))).toContain('Provider response · unvalidated · 0 captured material items')
})

it.each(['read','read_partial','source_gap'] as const)('renders and copies the exact authored acquisition state: %s',outcome=>{
 const event={kind:'authored_graph_reference_v1' as const,sequence:0,elapsed_ms:2,execution_event:{kind:'build_authored_reference_read_v1' as const,event_id:'recorded-event',sequence:8,capture_event_id:'capture',authorization_event_id:'authorization',node_id:'cedar-box',operation_event_ids:['object-read'],source_read_event_ids:['source-read'],returned_node_ids:['cedar-box'],outcome}};
 const captured=trace([event]);render(<BuddyContextTrace ownerActive trace={captured}/>);
 expect(screen.getByText(outcome==='read'?'Graph reference · read':outcome==='read_partial'?'Graph reference · partial read':'Graph reference · source gap')).toBeInTheDocument();
 expect(screen.getByText(/This status does not establish a claim/)).toBeInTheDocument();
 const copied=buddyTraceText(captured);expect(copied).toContain('Recorded APP event: recorded-event · cedar-box');expect(copied).toContain('source-read');expect(copied).toContain(outcome);
});
it('keeps selected unread references and prepared writer input distinct from provider transmission',()=>{
 const selected={kind:'authored_graph_reference_v1' as const,sequence:0,elapsed_ms:0,execution_event:{kind:'build_authored_references_captured_v1' as const,event_id:'selected',sequence:1,references:{schema:'dmb_authored_graph_references_v1' as const,references:[{schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:'world',native_world_id:'native',binding_version:1,graph_revision:'selected-revision',node_id:'cedar-box',label:'Cedar box'}]},read_graph_revision:'current-revision',turn_id:'turn',conversation_id:'conversation',attempt:1,submitted_intent_fingerprint:'a'.repeat(64)}};
 const prepared={kind:'authored_graph_reference_v1' as const,sequence:1,elapsed_ms:2,execution_event:{kind:'build_authored_provider_inclusion_v1' as const,event_id:'prepared',sequence:9,capture_event_id:'selected',references_sha256:'a'.repeat(64),source_read_event_ids:['source'],provider_attempt_id:'writer-attempt',envelope_sha256:'b'.repeat(64),material_sha256:'c'.repeat(64)}};
 const captured=trace([selected,prepared]);render(<BuddyContextTrace ownerActive trace={captured}/>);
 expect(screen.getByText('Graph references · selected, unread')).toBeInTheDocument();expect(screen.getByText('Graph references · prepared writer input')).toBeInTheDocument();expect(screen.getByText(/See provider lifecycle records for transmission and response/)).toBeInTheDocument();
 expect(buddyTraceText(captured)).toContain('writer-attempt');expect(buddyTraceText(captured)).toContain('current-revision');expect(screen.queryByText('response_received')).toBeNull();
});


it('distinguishes a raw retrieval fallback vote from an effective host action', () => {
  render(<BuddyContextTrace ownerActive={false} trace={trace([
    {kind:'context_snapshot',stage:'after',sequence:0,elapsed_ms:1,
      materials:[{item_id:'unvalidated-native-retrieval-result:attempt',state:'model_context',role:'assistant',text:'{\"operation\":\"finish_retrieval\"}'}]},
  ])} />)
  fireEvent.click(screen.getByText('Working context · after this turn'))
  expect(screen.getByRole('note')).toHaveTextContent('effective host selection is not available')
})


it('shows the recorded host selection for its matching raw decision', () => {
  const captured = trace([{kind:'context_snapshot',stage:'after',sequence:0,elapsed_ms:1,
    materials:[{item_id:'unvalidated-native-retrieval-result:attempt',state:'model_context',role:'assistant',text:'{}'}]}])
  captured.effective_retrieval_selections = [{sequence:18,controller_attempt_id:'attempt',operation:'select_candidates',selected_count:12}]
  render(<BuddyContextTrace ownerActive={false} trace={captured} />)
  fireEvent.click(screen.getByText('Working context · after this turn'))
  expect(screen.getByRole('note')).toHaveTextContent('Recorded host selection: select_candidates · 12 selected')
})


it('keeps the effective retrieval action alongside the single receipt-bound Build response', () => {
  const captured = trace([{kind:'context_snapshot',snapshot_kind:'provider_response',stage:'after',sequence:0,elapsed_ms:1,
    materials:[{item_id:'unvalidated-controller-decision:attempt:receipt',state:'model_context',role:'assistant',text:'{}'}]}])
  captured.effective_retrieval_selections = [{sequence:18,controller_attempt_id:'attempt',operation:'select_candidates',selected_count:12}]
  render(<BuddyContextTrace ownerActive={false} trace={captured} />)
  fireEvent.click(screen.getByText(/Provider response · unvalidated/))
  expect(screen.getByRole('note')).toHaveTextContent('Recorded host selection: select_candidates · 12 selected')
  expect(screen.queryByText('Working context · after this turn')).toBeNull()
})


it('matches a retained Plan Jev response to its recorded selection', () => {
  const captured = trace([{kind:'context_snapshot',stage:'after',sequence:0,elapsed_ms:1,
    materials:[{item_id:'unvalidated-plan-jev-result:plan-attempt',state:'model_context',role:'assistant',text:'{}'}]}])
  captured.effective_retrieval_selections = [{sequence:5,controller_attempt_id:'plan-attempt',operation:'finish_retrieval',selected_count:0}]
  render(<BuddyContextTrace ownerActive={false} trace={captured} />)
  fireEvent.click(screen.getByText('Working context · after this turn'))
  expect(screen.getByRole('note')).toHaveTextContent('Recorded host selection: finish_retrieval · 0 selected')
})


it.each(['unvalidated-plan-jev-result:scope-attempt', 'unvalidated-controller-decision:scope-attempt:receipt'])(
  'does not label an opening or scope response as a retrieval decision: %s', itemId => {
  render(<BuddyContextTrace ownerActive={false} trace={trace([{kind:'context_snapshot',stage:'after',sequence:0,elapsed_ms:1,
    materials:[{item_id:itemId,state:'model_context',role:'assistant',text:'{}'}]}])} />)
  fireEvent.click(screen.getByText('Working context · after this turn'))
  expect(screen.queryByRole('note')).toBeNull()
})

it('shows recorded execution activity immediately in the timeline tab', () => {
  render(<TraceTabContext.Provider value="timeline"><BuddyContextTrace replyDetails ownerActive={false}
    trace={trace([{kind:'provider_call', sequence:0, elapsed_ms:12, provider:'example', model:'jev', outcome:'response_received'}])} />
  </TraceTabContext.Provider>)
  expect(screen.getByRole('list', {name:'What happened'})).toBeVisible()
  expect(screen.getByText('Ask Jev')).toBeVisible()
  expect(screen.queryByText('jev')).not.toBeInTheDocument()
})


it('does not claim a cited reply has no evidence when the trace has no writer attribution', () => {
  render(<TraceTabContext.Provider value="evidence"><BuddyContextTrace replyDetails ownerActive={false} trace={trace([])} /></TraceTabContext.Provider>)
  expect(screen.queryByText('This trace does not identify evidence sent to the answer writer.')).not.toBeInTheDocument()
  expect(screen.queryByRole('region', {name:'Recorded retrieval evidence'})).not.toBeInTheDocument()
})

it('explains the two saved Build decisions and the exact stop without implying both were accepted', () => {
  const call = (sequence: number, attempt: string, elapsed_ms: number) => ({
    kind: 'provider_call' as const, sequence, elapsed_ms, provider_attempt_id: attempt,
    outcome: 'response_received' as const, provider: 'typesafe', model: 'jev', output_tokens: 10,
  })
  const decision = (sequence: number, attempt: string, question: string, selected: string) => ({
    kind: 'context_snapshot' as const, stage: 'after' as const, snapshot_kind: 'provider_response' as const,
    sequence, elapsed_ms: sequence * 1000,
    materials: [{item_id: `unvalidated-controller-decision:${attempt}:hash`, state: 'model_context' as const,
      role: 'assistant' as const, text: JSON.stringify({answers: {[question]: {selected}}}), source_reads: []}],
  })
  render(<TraceTabContext.Provider value="timeline"><BuddyContextTrace replyDetails ownerActive={false}
    trace={{...trace([
      call(0, 'opening', 1000), decision(1, 'opening', 'requested_work', 'other_creation'),
      call(2, 'scope', 2700), decision(3, 'scope', 'source_need', 'source_lookup'),
      {kind: 'failure', sequence: 4, elapsed_ms: 3619.66, code: 'build_execution_exception', phase: 'delivery'},
    ]), terminal_status: 'interrupted', stop_reason: 'source_preparation_missing',
      decision_actions: [{provider_attempt_id: 'opening', action: 'opening_validated', choice: 'other_creation'}]}} />
  </TraceTabContext.Provider>)
  const rows = within(screen.getByRole('list', {name: 'What happened'})).getAllByRole('listitem')
  expect(rows).toHaveLength(3)
  expect(rows[0]).toHaveTextContent('Other creation')
  expect(rows[0]).toHaveTextContent('Buddy validated')
  expect(rows[1]).toHaveTextContent('Look up sources')
  expect(rows[1]).toHaveTextContent('does not show Buddy accepting')
  expect(rows[2]).toHaveTextContent('3.6s')
  expect(rows[2]).toHaveTextContent('could not find it')
  expect(screen.queryByText(/output tokens|Provider call|build_execution_exception/)).not.toBeInTheDocument()
})

it('reports where a partial capture ends and keeps a recorded successful outcome', () => {
  render(<TraceTabContext.Provider value="timeline"><BuddyContextTrace replyDetails ownerActive={false}
    trace={{...trace([{kind: 'provider_call', provider_attempt_id: 'writer', sequence: 0, elapsed_ms: 15,
      provider: 'openai', model: 'writer-model', outcome: 'response_received'}]),
    capture_status: 'incomplete', decision_actions: [{provider_attempt_id: 'writer', action: 'reply_completed'}]}} />
  </TraceTabContext.Provider>)
  expect(screen.getByText('A response came back and was used in the saved result.')).toBeVisible()
  expect(screen.getByRole('note')).toHaveTextContent('The capture is partial')
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

it('distinguishes a retained passage from a new read of the same source', () => {
  const original = passage('A saved passage.')
  render(<TraceTabContext.Provider value="timeline"><BuddyContextTrace replyDetails ownerActive={false}
    trace={trace([{...original, kind: 'source_passage_reuse', origin_turn_id: 'original-turn',
      origin_attempt: 1, origin_read_event_id: 'original-read', origin_provider_attempt_id: 'original-provider'},
    {...original, sequence: 1, elapsed_ms: 1000}])} />
  </TraceTabContext.Provider>)
  const rows = within(screen.getByRole('list', {name: 'What happened'})).getAllByRole('listitem')
  expect(rows[0]).toHaveTextContent('Reused a saved source passage')
  expect(rows[0]).not.toHaveTextContent('Read a saved source')
  expect(rows[1]).toHaveTextContent('Read a saved source')
})

it('summarizes Plan placement ballots and shows when Buddy recorded request scope', () => {
  const captured = trace([
    {kind:'provider_call', sequence:0, elapsed_ms:500, provider:'typesafe', model:'jev',
      provider_attempt_id:'scope', outcome:'response_received'},
    {kind:'context_snapshot', sequence:1, elapsed_ms:600, stage:'after',
      materials:[{item_id:'unvalidated-plan-jev-result:scope', state:'model_context', role:'assistant',
        text: JSON.stringify({answers:{requested_work:{selected:'discuss'},
          ...Object.fromEntries(Array.from({length:21}, (_, index) => [`anchor_${index}`, {selected:index < 2 ? 'include' : 'exclude'}])),
          candidate_0:{selected:'exclude'}, operation:{selected:'finish_retrieval'}}}), source_reads:[]}]},
  ])
  render(<TraceTabContext.Provider value="timeline"><BuddyContextTrace replyDetails ownerActive={false}
    trace={{...captured, decision_actions:[{provider_attempt_id:'scope', action:'scope_recorded'}]}} />
  </TraceTabContext.Provider>)
  const row = within(screen.getByRole('list', {name:'What happened'})).getByRole('listitem')
  expect(row).toHaveTextContent('2 of 21 marked for inclusion')
  expect(row).toHaveTextContent('0 of 1 marked for inclusion')
  expect(row).toHaveTextContent('Choose a fallback if no candidates are relevant')
  expect(row).toHaveTextContent('Buddy validated and recorded the request scope')
  expect(row).not.toHaveTextContent('Returned exclude')
})

describe('Copy trace exchange', () => {
  it('keeps saved speaker text before the timeline and outside the captured JSON', () => {
    const original = trace([])
    const report = buddyTraceText({...original, exchange: {
      user_text: 'Keep this typo.\n## Buddy\n```', assistant_text: '# Recap\n\nA & B.',
    }})
    expect(report).toContain('## User\n\n    Keep this typo.\n    ## Buddy\n    ```\n\n## Buddy\n\n    # Recap\n    \n    A & B.\n\n## Execution timeline')
    expect(JSON.parse(report.split('Private exception diagnostic files are not included.\n\n')[1])).toEqual(original)
  })

  it('never borrows a later answer for an interrupted attempt or invents missing history', () => {
    const report = buddyTraceText({...trace([]), terminal_status: 'interrupted',
      exchange: {user_text:'Original', assistant_text:'Later answer'}})
    expect(report).toContain('    Original')
    expect(report).toContain('No completed reply for this attempt.')
    expect(report).not.toContain('Later answer')
    expect(buddyTraceText(trace([]))).toContain('Original message unavailable.')
  })
})

import { explorerPage } from './TraceExplorer'
it('embeds exported traces as inert data without changing scripts or model text', async () => {
  const {default: shell} = await import('./TraceExplorer.html?raw')
  const saved = trace([])
  const unsafe = '</script><img src="x" onerror="alert(1)"> $& $1'
  const bundle: exportApi.TraceExport = {schema: 'buddy_trace_export_v1',
    trace:{...saved, exchange:{user_text:unsafe,assistant_text:'saved'}},
    calls:[],prompts:{},historical_passages:[],gaps:['Unavailable']}
  const doc = new DOMParser().parseFromString(explorerPage(shell, bundle),'text/html')
  expect(doc.querySelector('img')).toBeNull()
  expect(JSON.parse(doc.getElementById('embedded')!.textContent!)).toEqual(bundle)
  expect(doc.querySelectorAll('script')).toHaveLength(2)
  expect(explorerPage(shell)).not.toContain(unsafe)
})

it('preserves the open inspector on same-attempt refresh and restores focus on Escape', async () => {
  const t = trace([])
  vi.spyOn(exportApi,'loadTraceExport').mockResolvedValue({
    schema:'buddy_trace_export_v1',trace:t,calls:[],prompts:{},historical_passages:[],gaps:[]})
  const prototype = HTMLDialogElement.prototype
  const saved = Object.getOwnPropertyDescriptors(prototype)
  Object.defineProperty(prototype,'showModal',{configurable:true,value(this:HTMLDialogElement){this.open=true}})
  Object.defineProperty(prototype,'close',{configurable:true,value(this:HTMLDialogElement){this.open=false}})
  try {
    const {rerender}=render(<BuddyContextTrace ownerActive={false} trace={t}/>)
    fireEvent.click(screen.getByText('Diagnostics',{selector:'summary'}))
    const button=screen.getByRole('button',{name:'Explore trace'})
    fireEvent.click(button)
    const viewer=await screen.findByTitle('Private trace')
    expect(viewer).toHaveAttribute('sandbox', 'allow-scripts')
    expect(screen.getByRole('button', {name:'Download empty viewer'})).toBeEnabled()
    rerender(<BuddyContextTrace ownerActive={false} trace={{...t,closed_at:null}}/>)
    expect(screen.getByTitle('Private trace')).toBe(viewer)
    expect(exportApi.loadTraceExport).toHaveBeenCalledTimes(1)
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}))
    await waitFor(()=>expect(button).toHaveFocus())
    expect(screen.queryByRole('dialog')).toBeNull()
  } finally {
    for(const key of ['showModal','close']){
      if(saved[key]) Object.defineProperty(prototype,key,saved[key])
      else Reflect.deleteProperty(prototype,key)
    }
    vi.restoreAllMocks()
  }
})

it('opens the inspector with technical details folded', () => {
  const record = trace([
    {kind:'failure',phase:'delivery',code:'plan_writer_completion_rejected',sequence:0,elapsed_ms:120},
    {kind:'failure',phase:'delivery',code:'plan_jev_delivery_failure',sequence:1,elapsed_ms:121},
  ])
  render(<ConversationReplyDetails id="result" loaded open initialTab="diagnostics" onOpenChange={() => {}}>
    <BuddyContextTrace replyDetails ownerActive={false} trace={{...record,terminal_status:'failed'}} />
  </ConversationReplyDetails>)
  const actions = screen.getByRole('group', {name:'Trace actions'})
  expect(within(actions).queryByRole('button', {name:'Explore trace'})).toBeNull()
  expect(screen.getByText('The Prompt').closest('details')).not.toHaveAttribute('open')
  expect(screen.getByRole('group', {name:'Trace actions'})).toBe(actions)
  expect(within(actions).getByRole('button', {name:'Copy trace'})).toBeVisible()
  expect(screen.getByText(/Provider and runtime events/).closest('details')).not.toHaveAttribute('open')
  expect(screen.queryByText(/could not finalize the writer/)).toBeNull()
})

it('copies a historical save and its subsequent Undo from the resolved export', () => {
  const t = trace([])
  const saved_document = {turn_id:t.turn_id,document_id:'page',title:'River',work_revision_id:'r1',
    change:{before:null,after:'River · revision 1',undo:{operation_id:'undo',receipt:'discarded'}}}
  const bundle: exportApi.TraceExport = {schema:'buddy_trace_export_v1',
    trace:{...t,exchange:{user_text:'Save',assistant_text:'Created',saved_document}},
    calls:[],prompts:{},historical_passages:[],gaps:[]}
  const text = buddyTraceText(t,bundle)
  expect(text).toContain('Created → River · revision 1')
  expect(text).toContain('Undone before this export.')
  expect(text).toContain('"work_revision_id": "r1"')
  expect(buddyTraceText(t)).not.toContain('## Saved document')
})

it('exports the Play field location and revision change',()=>{
  const t=trace([])
  const saved_document={kind:'play_field' as const,turn_id:t.turn_id,run_id:'run-a',field:'scene_note' as const,
    scene_id:'scene:gate',run_revision:2,review_revision:0,change:{before:'Notes 1',after:'Notes 2'}}
  const text=buddyTraceText(t,{schema:'buddy_trace_export_v1',trace:{...t,
    exchange:{user_text:'Add',assistant_text:'Updated',saved_document}},
    calls:[],prompts:{},historical_passages:[],gaps:[]})
  expect(text).toContain('## Saved Play field')
  expect(text).toContain('run-a · scene:gate')
  expect(text).toContain('Notes 1 → Notes 2')
})

it('exports Combat note location and revisions',()=>{
  const t=trace([])
  const saved_document={kind:'combat_note' as const,turn_id:t.turn_id,encounter_id:'gate',field:'notes' as const,
    participant_id:'east',revision:2,change:{before:'Notes 1',after:'Notes 2'}}
  const text=buddyTraceText(t,{schema:'buddy_trace_export_v1',trace:{...t,
    exchange:{user_text:'Add',assistant_text:'Updated',saved_document}},
    calls:[],prompts:{},historical_passages:[],gaps:[]})
  expect(text).toContain('## Saved Combat note')
  expect(text).toContain('gate · east')
  expect(text).toContain('Notes 1 → Notes 2')
})


it('keeps private preparation attached to the authorized export and its own writer', () => {
  const t = trace([])
  const recall = {
    provider_attempt_id: 'writer-id', adoption_id: 'adoption', decision_sha256: 'version',
    reference_sha256: 'ref', selection: 'unique_brief_overlap_v1' as const,
    origins: [{ conversation: 'original', turn: 'source', sequence: 2 }],
  }
  const withOrigin = {...t, exchange:{user_text:'Question', assistant_text:'Reply', creative_recalls:[recall]}}
  expect(buddyTraceText(withOrigin)).not.toContain('writer-id')
  const report = buddyTraceText(t, {schema:'buddy_trace_export_v1', trace:withOrigin,
    calls:[], prompts:{}, historical_passages:[], gaps:[]})
  expect(report).toContain('Writer request · writer-id')
  expect(report).toContain('Conversation original · message 2 · turn source')
  expect(report).toContain('Selection alone cannot establish use')
})
