import { webcrypto } from 'node:crypto';
import { beforeEach, expect, it, vi } from 'vitest';
import wire from '../test/nativePlayReceipt.json';
import type { WorldPlayAgentTurnRequestV1 } from '../api/types';
import { isWorldPlayGraphReceipt, playReceiptDigestsBound, isPlaySourceContext, playSourceContextDigestBound, isPlaySourceProvenanceBound } from './playContextProtocol';
import {isSurfaceEvidenceCompletion,surfaceEvidenceReceiptBound} from '../shared/surfaceEvidenceProtocol';
import { rulesCanonical, rulesDigest } from './rulesCanonical';

// Generated from tests.test_play_graph_context.fixture(), then serialized by the APP type owner.
const receipt = () => structuredClone(wire);
const request = (): WorldPlayAgentTurnRequestV1 => ({
  schema: 'dmb_agent_turn_request_v1', client_thread_id: 'thread', turn_id: 'turn',
  surface: { surface_id: 'play', instance_id: 'play' }, owner_scope: { kind: 'world', world_id: 'world-one' },
  primary_work: { kind: 'run', object_id: 'run-one', expected_revision: 3,
    play_content_basis: { edition_revision: 0, edition_revision_id: null, content_sha256: 'a'.repeat(64) } },
  play_target: { beat_id: 'beat:north', scene_id: 'scene:boardwalk', marker_grammar_version: 'v2' },
  client_work_state: 'saved_clean', graph_request: { mode: 'world', world_id: 'world-one', campaign_id: null,
    revision_pin: null, focus: { kind: 'none', session_id: null, campaign_id: null } }, graph_selection: null, message: 'Question',
});
beforeEach(() => vi.stubGlobal('crypto', webcrypto));
it('binds a look-ahead separately from the party scene', () => {
  const r = request();
  const result = receipt();
  r.play_target.inspected_scene_id = 'scene:later';
  expect(isWorldPlayGraphReceipt(result, r)).toBe(false);
  const withInspection = {...result, play_basis:{...result.play_basis, inspected_scene_id:'scene:later'}};
  expect(isWorldPlayGraphReceipt(withInspection, r)).toBe(true);
  expect(isWorldPlayGraphReceipt({...result, play_basis:{...result.play_basis, inspected_scene_id:r.play_target.scene_id}}, r)).toBe(false);
});
it('admits the actual APP receipt and Unicode saved-note commitments without fetching source bodies', async () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  expect(isWorldPlayGraphReceipt(receipt(), request())).toBe(true);
  expect(await playReceiptDigestsBound(receipt())).toBe(true);
  expect(fetch).not.toHaveBeenCalled();
});
it.each(['world', 'run', 'revision', 'edition', 'digest', 'beat', 'scene', 'missing-target', 'missing-edition', 'graphless'])('refuses a foreign submitted %s basis', kind => {
  const r = request();
  if (kind === 'world') r.owner_scope.world_id = 'other';
  if (kind === 'run') r.primary_work.object_id = 'other';
  if (kind === 'revision') r.primary_work.expected_revision++;
  if (kind === 'edition') Object.assign(r.primary_work.play_content_basis!, { edition_revision: 1, edition_revision_id: '00000000-0000-4000-8000-000000000002' });
  if (kind === 'digest') r.primary_work.play_content_basis!.content_sha256 = 'f'.repeat(64);
  if (kind === 'beat') r.play_target!.beat_id = 'beat:other';
  if (kind === 'scene') r.play_target!.scene_id = 'scene:other';
  if (kind === 'missing-target') delete r.play_target;
  if (kind === 'missing-edition') delete r.primary_work.play_content_basis;
  if (kind === 'graphless') r.graph_request = { mode: 'none' };
  expect(isWorldPlayGraphReceipt(receipt(), r)).toBe(false);
});
it.each(['schema', 'extra', 'marker', 'edition', 'origin', 'note', 'note-utf8', 'note-size', 'locator', 'handle', 'duplicate',
  'source-order', 'kind', 'source-size', 'tokens', 'plan-accounting', 'plan-packet', 'candidate', 'scope', 'selected-index'])('refuses malformed native %s metadata', async kind => {
  const r = receipt(), b = r.play_basis, e = r.play_sources.entries[0]!;
  if (kind === 'schema') r.schema = 'dmb_agent_plan_world_graph_context_receipt_v1';
  if (kind === 'extra') Object.assign(r, { plan_basis: b });
  if (kind === 'marker') b.beat_id = 'beat:UPPER:case';
  if (kind === 'edition') b.edition_revision = 1;
  if (kind === 'origin') b.content_sha256 = 'e'.repeat(64);
  if (kind === 'note') b.scene_note_sha256 = null as unknown as string;
  if (kind === 'note-utf8') b.scene_note = '\ud800';
  if (kind === 'note-size') b.scene_note = '🦉'.repeat(9000);
  if (kind === 'locator') e.locator.run_id = 'other';
  if (kind === 'handle') e.source_id = 'play-source:' + 'e'.repeat(64);
  if (kind === 'duplicate') r.play_sources.entries[1] = structuredClone(e);
  if (kind === 'source-order') r.play_sources.entries.reverse();
  if (kind === 'kind') e.source_kind = 'old_source';
  if (kind === 'source-size') e.text_utf8_bytes = 32769;
  if (kind === 'tokens') r.assembled_input.provider_envelope_input_tokens = 1024;
  if (kind === 'plan-accounting') r.assembled_input.source_token_accounting[0]!.source_kind = 'plan';
  if (kind === 'plan-packet') r.graph_packet.schema = 'dmb_plan_world_graph_packet_v1';
  if (kind === 'candidate') r.assembled_input.dispatched_assertion_ids.push('unadmitted');
  if (kind === 'scope') r.graph_authority.managed_world_id = 'other';
  if (kind === 'selected-index') r.graph_packet.selection_policy_version = 'parent_initial_retrieval_with_selected_source_index_v1';
  expect(isWorldPlayGraphReceipt(r)).toBe(false);
  expect(await playReceiptDigestsBound(r)).toBe(false);
});
it.each(['receipt', 'manifest', 'note', 'note-payload'])('rechecks the %s commitment even with a newly sealed outer receipt', async kind => {
  const r = receipt();
  if (kind === 'receipt') r.play_source_frame_sha256 = 'e'.repeat(64);
  if (kind === 'manifest') r.play_sources.manifest_sha256 = 'e'.repeat(64);
  if (kind === 'note') {
    r.play_basis.scene_note = 'Altered 🦉 text.';
    const e = r.play_sources.entries.find(e => e.source_kind === 'scene_note')!;
    e.text_utf8_bytes = new TextEncoder().encode(r.play_basis.scene_note).length;
    e.text_codepoints = Array.from(r.play_basis.scene_note).length;
  }
  if (kind === 'note-payload') r.play_sources.entries.find(e => e.source_kind === 'scene_note')!.payload_utf8_bytes++;
  if (kind !== 'receipt') {
    const { manifest_sha256: _, ...m } = r.play_sources;
    if (kind !== 'manifest') r.play_sources.manifest_sha256 = await rulesDigest(rulesCanonical(m));
    const { context_receipt_sha256: __, ...body } = r;
    r.context_receipt_sha256 = await rulesDigest(rulesCanonical(body));
  }
  expect(isWorldPlayGraphReceipt(r)).toBe(true);
  expect(await playReceiptDigestsBound(r)).toBe(false);
});

it('validates native completion and provenance as a distinct Play domain', async () => {
  const { nativePlayContextFixture, nativePlayProvenanceFixture, nativePlayRequestFixture } = await import('../test/nativePlayContextFixture');
  const { isWorldPlayContextProjection, isPlayContextProvenanceBound } = await import('./playContextProtocol');
  const r = nativePlayRequestFixture(), c = nativePlayContextFixture(r);
  expect(isWorldPlayContextProjection(c, () => true, r)).toBe(true);
  expect(await playReceiptDigestsBound(c.receipt)).toBe(true);
  expect(isPlayContextProvenanceBound(c.receipt, nativePlayProvenanceFixture(c), r.owner_scope.world_id)).toBe(true);
});
it.each(['source', 'plan-cast', 'basis', 'status', 'receipt', 'citation', 'text', 'extra', 'execution', 'replay'])('rejects a mismatched native completion: %s', async kind => {
  const { nativePlayContextFixture, nativePlayRequestFixture } = await import('../test/nativePlayContextFixture');
  const { isWorldPlayContextProjection } = await import('./playContextProtocol');
  const r = nativePlayRequestFixture(), c = nativePlayContextFixture(r), completion = c.completion!;
  if (kind === 'source') Object.assign(completion.answer_segments[0]!, { source_ids: ['play-source:' + 'f'.repeat(64)] });
  if (kind === 'plan-cast') completion.answer_segments = [{ kind: 'plan_claim', text: 'Foreign', plan_content_sha256: 'a'.repeat(64) }] as never;
  if (kind === 'basis') completion.answer_basis = 'world_graph';
  if (kind === 'status') completion.answer_context_status = 'graph_grounded';
  if (kind === 'receipt') completion.context_receipt_sha256 = 'f'.repeat(64);
  if (kind === 'citation') completion.citation_map = { schema: 'dmb_graph_citation_map_v2', context_receipt_sha256: c.receipt.context_receipt_sha256, entries: [] };
  if (kind === 'text') completion.answer_segments[0]!.text = '🦉'.repeat(4001);
  if (kind === 'extra') Object.assign(c, { plan_context: null });
  if (kind === 'execution') c.execution = {} as never;
  if (kind === 'replay') { c.completion = null; c.delivery_replay = true; }
  expect(isWorldPlayContextProjection(c, v => !!v && 'schema' in (v as object), r)).toBe(false);
});
it.each(['duplicate', 'run', 'runbook', 'binding', 'revision', 'scene', 'world', 'surface', 'selected'])('rejects a foreign native provenance: %s', async kind => {
  const { nativePlayContextFixture, nativePlayProvenanceFixture, nativePlayRequestFixture } = await import('../test/nativePlayContextFixture');
  const { isPlayContextProvenanceBound } = await import('./playContextProtocol');
  const c = nativePlayContextFixture(nativePlayRequestFixture()), p = nativePlayProvenanceFixture(c);
  if (kind === 'duplicate') p.supporting_work.push(structuredClone(p.supporting_work[0]!));
  if (kind === 'run') p.primary_work.revision = '4';
  if (kind === 'runbook') p.supporting_work[0]!.content_sha256 = 'f'.repeat(64);
  if (kind === 'binding') p.supporting_work.find(r => r.kind === 'dmb_play_graph_binding_v1')!.revision = '2';
  if (kind === 'revision') p.supporting_work.find(r => r.kind === 'world_graph_revision')!.revision = 'other';
  if (kind === 'scene') p.supporting_work.find(r => r.kind === 'dmb_play_current_scene_v1')!.object_id = 'scene:other';
  if (kind === 'world') p.world_id = 'other';
  if (kind === 'surface') p.surface_id = 'plan';
  if (kind === 'selected') p.selected_object.resolution = 'resolved';
  expect(isPlayContextProvenanceBound(c.receipt, p, 'world-one')).toBe(false);
});

it.each(['valid', 'wrong-map', 'duplicate', 'opened-flag', 'old-map', 'revision'])('validates native Graph citations without retyping them as Play claims: %s', async kind => {
  const { nativePlayContextFixture, nativePlayRequestFixture } = await import('../test/nativePlayContextFixture');
  const { isWorldPlayContextProjection } = await import('./playContextProtocol');
  const c = nativePlayContextFixture(nativePlayRequestFixture()), completion = c.completion!;
  const claim = { kind: 'graph_claim' as const, claim_id: 'claim-one', text: 'A supported World fact.', target_kind: 'assertion' as const,
    target_id: 'dynamic-target', graph_revision: c.receipt.graph_authority.graph_revision, evidence_ref_ids: ['evidence-one'] };
  completion.answer_segments.push(claim); completion.answer_basis = 'play_sources_plus_world_graph'; completion.answer_context_status = 'graph_grounded';
  const { kind: _, text: __, ...identity } = claim;
  completion.citation_map = { schema: 'dmb_graph_citation_map_v2', context_receipt_sha256: c.receipt.context_receipt_sha256,
    entries: [{ ...identity, source_opened: true, source_read_ids: ['read-one'] }] };
  const e = completion.citation_map.entries[0]!;
  if (kind === 'wrong-map') e.target_id = 'other';
  if (kind === 'duplicate') completion.citation_map.entries.push(structuredClone(e));
  if (kind === 'opened-flag') e.source_opened = false;
  if (kind === 'old-map') Object.assign(completion.citation_map, { schema: 'dmb_graph_citation_map_v1' });
  if (kind === 'revision') claim.graph_revision = 'other';
  expect(isWorldPlayContextProjection(c, () => true)).toBe(kind === 'valid');
});


it('admits only a sealed Graph-off Play source identity without source text or Graph authority', async () => {
  const {nativePlaySourceFixture} = await import('../test/nativePlayContextFixture');
  const r: WorldPlayAgentTurnRequestV1 = {...request(),graph_request:{mode:'none'}};
  const {context,provenance} = nativePlaySourceFixture(r);
  expect(isPlaySourceContext(context,r)).toBe(true);
  expect(await playSourceContextDigestBound(context)).toBe(true);
  expect(isPlaySourceProvenanceBound(context,provenance,r.owner_scope.world_id)).toBe(true);
  expect('scene_note' in context.basis).toBe(false);
  expect(isPlaySourceContext({...context,basis:{...context.basis,scene_note:'private text'}},r)).toBe(false);
  expect(isPlaySourceContext({...context,graph_authority:{}},r)).toBe(false);
  expect(isPlaySourceContext({...context,basis:{...context.basis,scene_id:'scene:elsewhere'}},r)).toBe(false);
  expect(isPlaySourceContext(context,{...r,graph_request:request().graph_request})).toBe(false);
  expect(await playSourceContextDigestBound({...context,basis_sha256:'0'.repeat(64)})).toBe(false);
  expect(isPlaySourceProvenanceBound(context,{...provenance,supporting_work:[...provenance.supporting_work,
    {...provenance.supporting_work[0],kind:'world_graph_revision'}]},r.owner_scope.world_id)).toBe(false);
  expect(isPlaySourceProvenanceBound(context,{...provenance,supporting_work:[...provenance.supporting_work,
    provenance.supporting_work[0]]},r.owner_scope.world_id)).toBe(false);
});

it.each(['valid', 'foreign-surface', 'missing-name', 'partial-read', 'graph-cast'])('validates named source-backed Play history: %s', async change => {
  const {nativePlayContextFixture, nativePlayRequestFixture} = await import('../test/nativePlayContextFixture');
  const {isWorldPlayContextProjection} = await import('./playContextProtocol');
  const c = nativePlayContextFixture(nativePlayRequestFixture());
  c.completion = {schema:'dmb_surface_source_completion_v1', surface_id:'play',
    context_receipt_sha256:c.receipt.context_receipt_sha256, answer_basis:'opened_source_passages',
    answer_context_status:'source_grounded', answer_segments:[{kind:'source_passage_claim',text:'Reedbridge notes describe three lanterns.'}],
    citation_map:null, source_citations:[{segment_index:0, text_sha256:'a'.repeat(64),
      provider_attempt_id:'11111111-1111-4111-8111-111111111111', envelope_sha256:'b'.repeat(64),
      read_event_id:'22222222-2222-4222-8222-222222222222', source_name:'Reedbridge notes',
      receipt:{source_read_id:'read-one',anchor_id:'anchor',evidence_ref_id:'evidence',source_artifact_id:'source',source_revision_id:'revision',
        outcome:'enough',content_sha256:'c'.repeat(64),line_start:5,line_end:5,returned_chars:40,truncated:false,evidence_sufficiency_status:'sufficient'}}]};
  if (change==='foreign-surface') c.completion.surface_id='plan';
  if (change==='missing-name') c.completion.source_citations[0]!.source_name='';
  if (change==='partial-read') c.completion.source_citations[0]!.receipt.truncated=true as never;
  if (change==='graph-cast') Object.assign(c.completion.answer_segments[0]!,{kind:'graph_claim',target_id:'invented'});
  expect(isWorldPlayContextProjection(c,()=>true)).toBe(change==='valid');
});

it('binds selected Play source context to the request and native World authority',async()=>{
  const r=receipt() as unknown as import('../api/types').WorldPlayGraphContextReceiptV1;
  const a=r.graph_authority;
  const ref:import('../api/types').AuthoredSourceReferenceV1={schema:'dmb_authored_source_reference_v1',managed_world_id:'world-one',native_world_id:a.native_world_id,binding_version:a.binding_version,knowledge_revision:a.graph_revision,source_artifact_id:'source',source_revision_id:'saved',evidence_ref_id:'anchor',content_sha256:'a'.repeat(64),selection_kind:'section',section_id:'b'.repeat(64),label:'Recap ending'};
  const refs:import('../api/types').AuthoredReferencesV2={schema:'dmb_authored_references_v2',references:[ref]};
  const pin={authority_id:'core',revision:'v1',descriptor_sha256:'a'.repeat(64)};
  r.authored_source_context={schema:'dmb_play_authored_source_context_v1',authority:{schema_version:'dmb_native_corpus_authority_v1',managed_world_id:'world-one',native_world_id:a.native_world_id,binding_version:a.binding_version,provisioning_id:null,revision_id:a.graph_revision,domain_ref:pin,profile_ref:pin,acquisition_epoch:1,scope:'gm_world_cross_campaign_source_inspection',role:'gm'},references:refs};
  const req={...request(),authored_references:refs};
  const {context_receipt_sha256:_,...body}=r;r.context_receipt_sha256=await rulesDigest(rulesCanonical(body));
  expect(isWorldPlayGraphReceipt(r,req)).toBe(true);expect(await playReceiptDigestsBound(r)).toBe(true);
  const citation={segment_index:0,text_sha256:'a'.repeat(64),provider_attempt_id:'11111111-1111-4111-8111-111111111111',envelope_sha256:'b'.repeat(64),read_event_id:'22222222-2222-4222-8222-222222222222',catalog_sha256:'c'.repeat(64),source_artifact_id:ref.source_artifact_id,native_source_revision_id:ref.source_revision_id,content_sha256:ref.content_sha256,excerpt_sha256:'d'.repeat(64),section_id:ref.section_id!,selector_policy:'markdown_sections_v1' as const,source_name:'Recap',section_title:'Ending',line_start:1,line_end:2};
  const completion:import('../api/types').SurfaceEvidenceCompletionV5={schema:'dmb_surface_evidence_completion_v5',surface_id:'play',context_receipt_sha256:r.context_receipt_sha256,answer_basis:'mixed_evidence',answer_context_status:'source_grounded',answer_segments:[{kind:'source_passage_claim',text:'The source describes the ending.'}],citation_map:null,source_citations:[],native_source_citations:[],native_body_citations:[citation]};
  expect(isSurfaceEvidenceCompletion(completion,r.context_receipt_sha256,'play')).toBe(true);
  expect(surfaceEvidenceReceiptBound(completion,r)).toBe(true);
  const {isWorldPlayContextProjection}=await import('./playContextProtocol');
  const context={schema:'dmb_agent_play_world_graph_context_response_v1',receipt:r,completion,execution:null,delivery_replay:false};
  expect(isWorldPlayContextProjection(context,()=>false,req)).toBe(true);
  expect(isWorldPlayContextProjection({...context,completion:{...completion,native_body_citations:[{...citation,native_source_revision_id:'newer'}]}},()=>false,req)).toBe(false);
  expect(surfaceEvidenceReceiptBound(completion,{...r,authored_source_context:undefined})).toBe(false);
  for(const change of [{source_artifact_id:'foreign'},{native_source_revision_id:'newer'},{content_sha256:'f'.repeat(64)},{section_id:'e'.repeat(64)},{selector_policy:'native_full_document_v1' as const}]){
    expect(surfaceEvidenceReceiptBound({...completion,native_body_citations:[{...citation,...change}]},r)).toBe(false);
  }
  expect(isWorldPlayGraphReceipt(r,request())).toBe(false);
  expect(isWorldPlayGraphReceipt(receipt(),req)).toBe(false);
  for(const change of ['world','revision','binding','extra'] as const){
    const bad=structuredClone(r),ctx=bad.authored_source_context!;
    if(change==='world')ctx.authority.managed_world_id='foreign';
    if(change==='revision')ctx.authority.revision_id='other';
    if(change==='binding')ctx.authority.binding_version++;
    if(change==='extra')Object.assign(ctx,{unowned:true});
    expect(isWorldPlayGraphReceipt(bad,req)).toBe(false);
  }
});


import sharedPlay from '../test/surface-native-play-http.json';
import sharedPlan from '../test/surface-native-http.json';
import {isSharedPlayReceipt,isWorldPlayContextProjection,isPlayContextProvenanceBound,sharedPlayGraphResponseMatches} from './playContextProtocol';
it('adopts actual ordinary APP/Core/SDK Play wire and exact source citation without an old Graph receipt',async()=>{
  const value=structuredClone(sharedPlay);
  const request=value.request as WorldPlayAgentTurnRequestV1;
  expect(isSharedPlayReceipt(value.response.play_context.receipt,request)).toBe(true);
  expect(isWorldPlayContextProjection(value.response.play_context,()=>true,request)).toBe(true);
  expect(isPlayContextProvenanceBound(value.response.play_context.receipt,value.provenance,request.owner_scope.world_id)).toBe(true);
  expect(await playReceiptDigestsBound(value.response.play_context.receipt)).toBe(true);
  expect(sharedPlayGraphResponseMatches(value.response.play_context.receipt,value.response.graph)).toBe(true);
  expect(value.response.play_context.completion.native_body_citations).toHaveLength(1);
});
it('binds a pending Play reply only to its exact question and an unacquired Graph response', () => {
  const value = structuredClone(sharedPlay);
  const request = value.request as WorldPlayAgentTurnRequestV1;
  const { receipt } = value.response.play_context;
  const pending = {schema:'dmb_native_play_world_pending_v1', managed_world_id:request.owner_scope.world_id, question:request.message};
  const deferred = {...receipt, source_authority:pending, native_query:{...pending}};
  const graph = {...value.response.graph, world_id:null, revision_id:null};
  expect(isSharedPlayReceipt(deferred, request)).toBe(true);
  expect(sharedPlayGraphResponseMatches(deferred, graph)).toBe(true);
  expect(sharedPlayGraphResponseMatches(deferred, {...graph, world_id:'native-world', revision_id:'rev:unacquired'})).toBe(false);
  expect(isSharedPlayReceipt({...deferred, native_query:{...pending, question:'another question'}}, request)).toBe(false);
  expect(isSharedPlayReceipt({...deferred, source_authority:{...pending, managed_world_id:'foreign'}}, request)).toBe(false);
  expect(isSharedPlayReceipt({...deferred, native_query:{...pending, authority:receipt.native_query.authority}}, request)).toBe(false);
  expect(isSharedPlayReceipt(deferred, {...request, message:'another question'})).toBe(false);
});

it('joins acquired Play Graph identity even when the saved reply cites only a source body', () => {
  const value = structuredClone(sharedPlay);
  const request = value.request as WorldPlayAgentTurnRequestV1;
  const context = value.response.play_context;
  const pending = {schema:'dmb_native_play_world_pending_v1', managed_world_id:request.owner_scope.world_id, question:request.message};
  const receipt = {...context.receipt, source_authority:pending, native_query:pending};
  const settled = {context_receipt_sha256:receipt.context_receipt_sha256,
    producing_provider_attempt_id:context.completion.producing_provider_attempt_id,
    managed_world_id:pending.managed_world_id, native_world_id:'native-world', settled_revision_id:'rev:settled',
    statements:[], assertions:[]};
  const graph = {...value.response.graph, world_id:settled.native_world_id, revision_id:settled.settled_revision_id};
  expect(isWorldPlayContextProjection({...context,receipt,settled_world_graph:settled},()=>true,request)).toBe(true);
  expect(sharedPlayGraphResponseMatches(receipt,graph,settled)).toBe(true);
  expect(sharedPlayGraphResponseMatches(receipt,graph)).toBe(false);
  expect(sharedPlayGraphResponseMatches(receipt,{...graph,revision_id:'rev:foreign'},settled)).toBe(false);
  expect(isWorldPlayContextProjection({...context,receipt,settled_world_graph:{...settled,
    managed_world_id:'foreign'}},()=>true,request)).toBe(false);
});

it('reopens a saved Play Graph reply carrying the current audience qualification',async()=>{
  const {request,response}=structuredClone(sharedPlay);
  const context=response.play_context;
  const managedWorld=request.owner_scope.world_id;
  const pending={schema:'dmb_native_play_world_pending_v1',managed_world_id:managedWorld,question:request.message};
  const {context_receipt_sha256:_,...original}=context.receipt;
  const body={...original,source_authority:pending,native_query:pending};
  const receipt={...body,context_receipt_sha256:await rulesDigest(rulesCanonical(body))};
  const plan=sharedPlan.context.completion;
  const claim=plan.answer_segments.find(segment=>segment.kind==='native_assertion_claim');
  if(!claim?.qualifications?.length)throw new Error('Expected the captured Graph assertion fixture');
  const {standing,...common}=claim.qualifications[0]!;
  const audience={...common,lifecycle:'active',explicit_release_allowed:false};
  const savedCitation={...plan.native_assertion_citations[0]!,segment_index:0,
    context_receipt_sha256:receipt.context_receipt_sha256,managed_world_id:managedWorld,
    provider_attempt_id:context.completion.producing_provider_attempt_id};
  const settled_world_graph={context_receipt_sha256:receipt.context_receipt_sha256,
    producing_provider_attempt_id:savedCitation.provider_attempt_id,managed_world_id:managedWorld,
    native_world_id:savedCitation.native_world_id,settled_revision_id:savedCitation.read_revision_id,
    statements:[],assertions:[[savedCitation.assertion_id,savedCitation.assertion_sha256]]};
  const segment={...claim,assertion_ids:[savedCitation.assertion_id]};
  const completion={...context.completion,context_receipt_sha256:receipt.context_receipt_sha256,
    answer_context_status:'graph_grounded',answer_segments:[{...segment,qualifications:[audience]}],
    native_body_citations:[],native_assertion_citations:[savedCitation]};
  const saved={...context,receipt,completion,settled_world_graph,delivery_replay:true};
  expect(isWorldPlayContextProjection(saved,()=>true,undefined,true)).toBe(true);
  expect(await playReceiptDigestsBound(receipt)).toBe(true);
  for(const invalid of [{...audience,standing},{...audience,lifecycle:'provisional'},
    {...audience,explicit_release_allowed:'false'},{...common,lifecycle:'active'}]){
    const malformed={...saved,completion:{...completion,answer_segments:[{...segment,qualifications:[invalid]}]}};
    expect(isWorldPlayContextProjection(malformed,()=>true,undefined,true)).toBe(false);
  }
});

it.each(['run','edition','manifest','note','source-role','foreign-graph','completion-surface'])('refuses altered ordinary native Play presentation: %s',mutation=>{
  const value=structuredClone(sharedPlay),receipt=value.response.play_context.receipt;
  if(mutation==='run')receipt.work_context.play_basis.run_id='foreign';
  if(mutation==='edition')receipt.work_context.play_basis.content_sha256='f'.repeat(64);
  if(mutation==='manifest')receipt.work_context.play_sources.entries.pop();
  if(mutation==='note')receipt.work_context.play_basis.scene_note='Changed note';
  if(mutation==='source-role')receipt.work_context.play_sources.entries.forEach(e=>e.source_kind='scene_note');
  if(mutation==='foreign-graph')value.response.graph.world_id='foreign';
  if(mutation==='completion-surface')value.response.play_context.completion.surface_id='plan';
  const accepted=isWorldPlayContextProjection(value.response.play_context,()=>true,value.request as WorldPlayAgentTurnRequestV1)
    &&sharedPlayGraphResponseMatches(receipt,value.response.graph);
  expect(accepted).toBe(false);
});


async function largeNativePlayReceipt() {
  const r=structuredClone(sharedPlay.response.play_context.receipt);
  // NativeProviderInput owns unique retained-history pins and has no legacy packet byte bound.
  r.assembled_input.included_history=Array.from({length:1200},(_,i)=>({
    turn_id:`00000000-0000-4000-8000-${i.toString(16).padStart(12,'0')}`,answer_sha256:'a'.repeat(64),
  }));
  const {context_receipt_sha256:_,...body}=r;
  r.context_receipt_sha256=await rulesDigest(rulesCanonical(body));
  return r;
}
it('verifies a complete shared native Play receipt beyond the old Graph packet byte bound',async()=>{
  const r=await largeNativePlayReceipt();
  expect(new TextEncoder().encode(rulesCanonical(r)).length).toBeGreaterThan(131072);
  expect(isSharedPlayReceipt(r)).toBe(true);
  expect(await playReceiptDigestsBound(r)).toBe(true);
});
it.each(['receipt','manifest','note','note-payload','foreign-work'] as const)(
  'still rejects %s corruption in a large shared native Play receipt',async mutation=>{
    const r=await largeNativePlayReceipt();
    if(mutation==='receipt')r.context_receipt_sha256='e'.repeat(64);
    if(mutation==='manifest')r.work_context.play_sources.manifest_sha256='e'.repeat(64);
    if(mutation==='note')r.work_context.play_basis.scene_note+=' Changed.';
    if(mutation==='note-payload'){
      r.work_context.play_sources.entries.find(e=>e.source_kind==='scene_note')!.payload_utf8_bytes++;
      const {manifest_sha256:_,...body}=r.work_context.play_sources;
      r.work_context.play_sources.manifest_sha256=await rulesDigest(rulesCanonical(body));
    }
    if(mutation==='foreign-work')r.work_context.play_basis.world_id='foreign';
    if(mutation!=='receipt'){
      const {context_receipt_sha256:_,...body}=r;
      r.context_receipt_sha256=await rulesDigest(rulesCanonical(body));
    }
    expect(await playReceiptDigestsBound(r)).toBe(false);
  });
