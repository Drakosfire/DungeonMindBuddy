import {it,expect} from 'vitest';
import wire from '../test/surface-native-http.json';
import {graphReferenceReply,isBuildGraphReferenceCompletion,isSurfaceNativeReceipt,isSurfaceNativeCompletion,isSurfaceNativeContext} from './surfaceNativeProtocol';
import type {SurfaceNativeContextReceiptV1,SurfaceNativeWorkContextV1} from '../api/types';
// Captured from the real provider-free Plan HTTP/APP/Core/SDK boundary test.
const context=()=>structuredClone(wire.context);
const work=(v:unknown):v is SurfaceNativeWorkContextV1=>typeof v==='object'&&v!==null&&'surface_id' in v&&v.surface_id==='plan';
it('consumes the actual shared HTTP wire without fabricating a historical Plan receipt',()=>{
  const c=context();expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(true);
  expect(isSurfaceNativeCompletion(c.completion,c.receipt as SurfaceNativeContextReceiptV1)).toBe(true);
});
it.each(['producer','root','revision','assertion','unsupported','foreign-surface','legacy','extra','empty','duplicate'])('refuses changed shared answer presentation: %s',mutation=>{
  const c=context(),answer=c.completion,cite=answer.native_assertion_citations[0]!;
  if(mutation==='producer')cite.provider_attempt_id='00000000-0000-4000-8000-000000000001';
  if(mutation==='root')cite.context_receipt_sha256='0'.repeat(64);
  if(mutation==='revision')cite.read_revision_id='rev:foreign';
  if(mutation==='assertion')cite.assertion_sha256='0'.repeat(64);
  if(mutation==='unsupported')answer.native_assertion_citations=[];
  if(mutation==='foreign-surface')answer.surface_id='play';
  if(mutation==='legacy')Object.assign(answer,{schema:'dmb_surface_evidence_completion_v7'});
  if(mutation==='extra')Object.assign(answer,{citation_map:null});
  if(mutation==='empty')answer.answer_segments=[];
  if(mutation==='duplicate')answer.native_assertion_citations.push({...cite});
  expect(isSurfaceNativeCompletion(answer,c.receipt as SurfaceNativeContextReceiptV1)).toBe(false);
});
it.each(['old-query','foreign-world','epoch','provider-budget','extra-root','extra-query','duplicate-history'])('refuses changed receipt shape: %s',mutation=>{
  const c=context(),r=c.receipt;
  if(mutation==='old-query')Object.assign(r.native_query,{schema:'dmb_native_plan_query_v1'});
  if(mutation==='foreign-world')r.source_authority.managed_world_id='foreign';
  if(mutation==='epoch')r.native_query.authority.acquisition_epoch++;
  if(mutation==='provider-budget')r.assembled_input.context_window_limit=1;
  if(mutation==='extra-root')Object.assign(r,{graph_capability:null});
  if(mutation==='extra-query')Object.assign(r.native_query,{fallback_graph_revision:'old'});
  if(mutation==='duplicate-history')r.assembled_input.included_history=[{turn_id:wire.source.turn_id,answer_sha256:'a'.repeat(64)},{turn_id:wire.source.turn_id,answer_sha256:'a'.repeat(64)}];
  expect(isSurfaceNativeReceipt(r,work)).toBe(false);
});

import authoredWire from '../test/surface-native-authored.json';
import {isNativePlanQuery,isNativeGraphQuery} from './nativeStatementAnswerProtocol';
const authoredContext=()=>structuredClone(authoredWire);
const buildWork=(v:unknown):v is SurfaceNativeWorkContextV1=>typeof v==='object'&&v!==null&&'surface_id' in v&&v.surface_id==='build';
it('accepts typed Graph Review receipts only in native Build and rejects an action on clarification',()=>{
 const c=authoredContext();
 const completion={schema:'dmb_build_graph_reference_completion_v1',context_receipt_sha256:c.receipt.context_receipt_sha256,
   disposition:'ready',action_id:'11111111-1111-4111-8111-111111111111',placement_sha256:'a'.repeat(64)};
 const envelope={schema:'dmb_agent_surface_native_context_response_v1',delivery_replay:false,
   execution:{schema:'dmb_agent_plan_world_graph_execution_projection_v1',claimability:'completed',authorization_state:'response_received',automatic_redispatch:false}};
 expect(isSurfaceNativeContext({...envelope,...c,completion},buildWork,()=>true)).toBe(true);
 const plan=context();
 expect(isSurfaceNativeContext({...envelope,receipt:plan.receipt,completion:{...completion,
   context_receipt_sha256:plan.receipt.context_receipt_sha256}},work,()=>true)).toBe(false);
 const refusal={...completion,disposition:'wrong_kind',action_id:null,placement_sha256:null};
 if (!isBuildGraphReferenceCompletion(refusal,c.receipt.context_receipt_sha256)) throw new Error('Refusal failed to decode');
 expect(graphReferenceReply(refusal)).toContain('different classification');
 expect(isBuildGraphReferenceCompletion({...refusal,action_id:completion.action_id},c.receipt.context_receipt_sha256)).toBe(false);
});
it('renders the actual APP-read and SDK-writer human target wire without turning it into search or historical Plan evidence',()=>{
  const c=authoredContext(),q=c.receipt.native_query;
  expect(q.discovered_entity_ids).toEqual([]);expect(q.matches).toEqual([]);expect(q.assertion_matches).toEqual([]);
  expect(q.authored_targets[0]!.matches.length).toBeGreaterThan(0);
  expect(q.authored_targets[0]!.assertion_matches.length).toBeGreaterThan(0);
  expect(isNativePlanQuery(q,c.receipt.work_context.source_basis.world_id)).toBe(false);
  expect(isNativeGraphQuery(q,c.receipt.work_context.source_basis.world_id)).toBe(true);
  expect(isSurfaceNativeReceipt(c.receipt,buildWork)).toBe(true);
  expect(isSurfaceNativeCompletion(c.completion,c.receipt as SurfaceNativeContextReceiptV1)).toBe(true);
});
it.each(['origin','node','members','duplicate','missing-statement','missing-assertion','hidden-gap','extra'])('refuses altered authored target presentation: %s',mutation=>{
  const c=authoredContext(),target=c.receipt.native_query.authored_targets[0]!;
  if(mutation==='origin')target.selection_revision_id='';
  else if(mutation==='node')target.node_id='ent:other';
  else if(mutation==='members')target.assertion_matches[0]!.discovered_entity_ids.push(target.node_id);
  else if(mutation==='duplicate')c.receipt.native_query.authored_targets.push(structuredClone(target));
  else if(mutation==='missing-statement')target.matches=[];
  else if(mutation==='missing-assertion')target.assertion_matches=[];
  else if(mutation==='hidden-gap'){target.status='partial';target.gap_codes=[];}
  else Object.assign(target,{provider_attempt_id:'invented-model-origin'});
  expect(isSurfaceNativeReceipt(c.receipt,buildWork)&&isSurfaceNativeCompletion(c.completion,c.receipt as SurfaceNativeContextReceiptV1)).toBe(false);
});


import buildWire from '../test/surface-native-build-http.json';
it('accepts the actual Build proposal acknowledgement only on its shared Build context',()=>{
  const c=structuredClone(buildWire.proposal_wire.response.knowledge_context);
  expect(isSurfaceNativeContext(c,buildWork,()=>true)).toBe(true);
  expect(isSurfaceNativeCompletion(c.completion,c.receipt as SurfaceNativeContextReceiptV1)).toBe(false);
  const plan=context();
  Object.assign(plan,{completion:{...c.completion,context_receipt_sha256:plan.receipt.context_receipt_sha256}});
  expect(isSurfaceNativeContext(plan,work,()=>true)).toBe(false);
  c.completion.context_receipt_sha256='0'.repeat(64);
  expect(isSurfaceNativeContext(c,buildWork,()=>true)).toBe(false);
});

it('accepts the actual native image preparation acknowledgement only for Build',()=>{
  const c=structuredClone(buildWire.image_context);
  expect(isSurfaceNativeContext(c,buildWork,()=>true)).toBe(true);
  expect(isSurfaceNativeCompletion(c.completion,c.receipt as SurfaceNativeContextReceiptV1)).toBe(false);
  const plan=context();
  Object.assign(plan,{completion:{...c.completion,context_receipt_sha256:plan.receipt.context_receipt_sha256}});
  expect(isSurfaceNativeContext(plan,work,()=>true)).toBe(false);
});
it.each(['root','basis','extra','producer'])('refuses changed native image acknowledgement: %s',mutation=>{
  const c=structuredClone(buildWire.image_context);
  if(mutation==='root')c.completion.context_receipt_sha256='0'.repeat(64);
  if(mutation==='basis')c.completion.answer_basis='prepared_page_proposal';
  if(mutation==='producer')c.completion.provider_attempt_id='not-an-id';
  if(mutation==='extra')Object.assign(c.completion,{native_assertion_citations:[]});
  expect(isSurfaceNativeContext(c,buildWork,()=>true)).toBe(false);
});


it('adopts V4 object navigation while preserving exact authored-target citation validation',()=>{
  const c=authoredContext();
  const q={...c.receipt.native_query,schema:'dmb_native_graph_query_v4',object_matches:[]};
  const receipt={...c.receipt,native_query:q};
  const world=c.receipt.work_context.source_basis.world_id;
  expect(isNativeGraphQuery(q,world)).toBe(true);
  expect(isSurfaceNativeReceipt(receipt,buildWork)).toBe(true);
  expect(isSurfaceNativeCompletion(c.completion,receipt as SurfaceNativeContextReceiptV1)).toBe(true);
  const missing={...receipt,native_query:{...q,authored_targets:[]}};
  expect(isSurfaceNativeCompletion(c.completion,missing as SurfaceNativeContextReceiptV1)).toBe(false);
});

it.each(['missing','foreign','duplicate','extra','blank'])('rejects a V4 object catalog outside exact discovered roots: %s',mutation=>{
  const c=authoredContext();
  const roots=['ent:one','ent:two'];
  const q={...c.receipt.native_query,schema:'dmb_native_graph_query_v4',discovered_entity_ids:roots,
    object_matches:roots.map(entity_id=>({entity_id,label:entity_id}))};
  expect(isNativeGraphQuery(q,c.receipt.work_context.source_basis.world_id)).toBe(true);
  if(mutation==='missing')q.object_matches.pop();
  else if(mutation==='foreign')q.object_matches[0]!.entity_id='ent:foreign';
  else if(mutation==='duplicate')q.object_matches[1]!.entity_id=roots[0]!;
  else if(mutation==='extra')Object.assign(q.object_matches[0]!,{revision:'invented'});
  else q.object_matches[0]!.label='';
  expect(isNativeGraphQuery(q,c.receipt.work_context.source_basis.world_id)).toBe(false);
});


it('refuses campaign-scoped V4 presentation even with an empty authored catalog',()=>{
  const c=authoredContext();
  const q={...c.receipt.native_query,schema:'dmb_native_graph_query_v4',object_matches:[],authored_targets:[],
    authority:{...c.receipt.native_query.authority,scope_mode:'campaign',campaign_id:'c1'}};
  expect(isNativeGraphQuery(q,c.receipt.work_context.source_basis.world_id)).toBe(false);
});


import providerCapacityWire from '../test/surface-native-provider-capacity-http.json';
it('accepts the actual current Plan HTTP receipt with provider-owned capacity',()=>{
  const c=structuredClone(providerCapacityWire.context);
  expect(c.receipt.assembled_input.context_window_limit).toBeNull();
  expect(c.receipt.assembled_input.output_token_reserve).toBe(0);
  expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(true);
  expect(isSurfaceNativeContext(c,work,()=>true)).toBe(true);
});
it.each([0,-1,'128000',false,undefined,Number.NaN])('refuses malformed current provider capacity %s',window=>{
  const c=structuredClone(providerCapacityWire.context);
  Object.assign(c.receipt.assembled_input,{context_window_limit:window});
  expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(false);
});
it.each(['count','reserve','hash','world'])('provider-owned capacity preserves current %s presentation checks',change=>{
  const c=structuredClone(providerCapacityWire.context);
  if(change==='count')c.receipt.assembled_input.provider_envelope_input_tokens=-1;
  if(change==='reserve')c.receipt.assembled_input.output_token_reserve=-1;
  if(change==='hash')c.receipt.assembled_input.assembled_input_sha256='not-a-hash';
  if(change==='world')c.receipt.source_authority.managed_world_id='foreign';
  expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(false);
});


it('accepts semantic initial input only for fresh Build, preserving old receipt readers',()=>{
  const build=structuredClone(buildWire.proposal_wire.response.knowledge_context.receipt);
  expect(isSurfaceNativeReceipt(build,buildWork)).toBe(true);
  Object.assign(build.assembled_input,{assembler_version:'native_build_semantic_initial_v2'});
  expect(isSurfaceNativeReceipt(build,buildWork)).toBe(true);
  const plan=context().receipt;
  Object.assign(plan.assembled_input,{assembler_version:'native_build_semantic_initial_v2'});
  expect(isSurfaceNativeReceipt(plan,work)).toBe(false);
  Object.assign(build.assembled_input,{assembler_version:'unknown-native-input'});
  expect(isSurfaceNativeReceipt(build,buildWork)).toBe(false);
});


it.each(['valid','foreign','build-draft','play','world','foreign-world','recap','bad-session','wrong-type','unknown-key'])('validates saved authored-page claims against their World and origin: %s',mutation=>{
  const c=context();const world=c.receipt.work_context.plan_basis.world_id;
  const segment={kind:'related_page_claim' as const,text:'The saved Edge page describes the old bath house.',
    read_id:'00000000-0000-4000-8000-000000000001',page:{world_id:world,
      document_id:'00000000-0000-4000-8000-000000000002',registry_revision:3,title:'Edge',visibility:'internal' as const,content_sha256:'a'.repeat(64)}};
  const answer={...c.completion,answer_segments:[segment],answer_context_status:'authored_grounded',
    native_body_citations:[],native_clause_citations:[],native_assertion_citations:[],saved_source_citations:[]};
  if(mutation==='foreign')segment.page.world_id='foreign';
  if(mutation==='build-draft')Object.assign(segment,{kind:'draft_reference_claim',draft_record_id:segment.read_id});
  if(mutation==='play')Object.assign(answer,{surface_id:'play'});
  if(['recap','bad-session','wrong-type','unknown-key'].includes(mutation)) {
    Object.assign(segment.page,{recap:{
      document_class:mutation==='wrong-type'?'lore':'recap',campaign_id:'east',
      session:mutation==='bad-session'?0:31,...(mutation==='unknown-key'?{extra:true}:{}),
    }});
  }
  if(['world','foreign-world','recap','bad-session','wrong-type','unknown-key'].includes(mutation)) {
    Object.assign(answer,{surface_id:'workspace'});
    Object.assign(c.receipt,{work_context:{surface_id:'world',origin_surface_id:'workspace',world_id:world}});
    if(mutation==='foreign-world')segment.page.world_id='foreign';
  }
  expect(isSurfaceNativeCompletion(answer,c.receipt as SurfaceNativeContextReceiptV1)).toBe(mutation==='valid'||mutation==='world'||mutation==='recap');
});


it('accepts only the shared connected-page review on Plan, not other Build collaborations',()=>{
 const c=context();const answer:any=c.completion;
 answer.answer_segments=[];answer.answer_context_status='discussion';
 answer.native_assertion_citations=[];answer.native_clause_citations=[];answer.native_body_citations=[];answer.saved_source_citations=[];
 answer.collaboration={kind:'connected_page',title:'The Old Bath House',read_id:'11111111-1111-4111-8111-111111111111',quote:'A saved Worldbuilding passage.',person_label:null,relationships:[],instructions:'Scaffold only'};
 expect(isSurfaceNativeCompletion(answer,c.receipt as SurfaceNativeContextReceiptV1)).toBe(true);
 answer.collaboration={kind:'questions',questions:['Which entrance?']};
 expect(isSurfaceNativeCompletion(answer,c.receipt as SurfaceNativeContextReceiptV1)).toBe(false);
});


import openingWire from '../test/surface-native-plan-opening-http.json';
import playWire from '../test/surface-native-play-http.json';
it('accepts the actual request-admitted Plan HTTP wire without inventing SDK accounting',()=>{
  const c=structuredClone(openingWire.context);
  expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(true);
  expect(isSurfaceNativeContext(c,work,()=>true)).toBe(true);
  expect(c.receipt.assembled_input.assembler_version).toBe('native_plan_request_admission_v1');
  expect(c.receipt.assembled_input).not.toHaveProperty('provider_envelope_input_tokens');
  expect(c.receipt.assembled_input).not.toHaveProperty('assembled_input_sha256');
});
it('keeps finite request-admission capacity coherent',()=>{
  const c=structuredClone(openingWire.context);
  Object.assign(c.receipt.assembled_input,{context_window_limit:100,output_token_reserve:10});
  expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(true);
  c.receipt.assembled_input.output_token_reserve=101;
  expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(false);
});
it.each(['version','missing','extra','fake-sdk-count','manifest-format','intent-format','dialogue-format',
  'tokenizer-name','tokenizer-version','negative-reserve','fractional-reserve','zero-limit','negative-limit',
  'fractional-limit','string-limit','reserve-exceeds-limit','foreign-world','epoch'])(
  'refuses malformed Plan request admission: %s',change=>{
  const c=structuredClone(openingWire.context),input=c.receipt.assembled_input;
  if(change==='version')Object.assign(input,{assembler_version:'unknown-native-request'});
  else if(change==='missing')Reflect.deleteProperty(input,'manifest_sha256');
  else if(change==='extra')Object.assign(input,{extra:true});
  else if(change==='fake-sdk-count')Object.assign(input,{provider_envelope_input_tokens:0});
  else if(change==='manifest-format')input.manifest_sha256='invalid';
  else if(change==='intent-format')input.submitted_intent_sha256='invalid';
  else if(change==='dialogue-format')input.dialogue_sha256='invalid';
  else if(change==='tokenizer-name')input.tokenizer_name='';
  else if(change==='tokenizer-version')input.tokenizer_version='';
  else if(change==='negative-reserve')input.output_token_reserve=-1;
  else if(change==='fractional-reserve')input.output_token_reserve=0.5;
  else if(change==='zero-limit')input.context_window_limit=0;
  else if(change==='negative-limit')input.context_window_limit=-1;
  else if(change==='fractional-limit')input.context_window_limit=0.5;
  else if(change==='string-limit')Object.assign(input,{context_window_limit:'100'});
  else if(change==='reserve-exceeds-limit')Object.assign(input,{context_window_limit:10,output_token_reserve:11});
  else if(change==='foreign-world')c.receipt.source_authority.managed_world_id='foreign';
  else c.receipt.native_query.authority.acquisition_epoch++;
  expect(isSurfaceNativeReceipt(c.receipt,work)).toBe(false);
});
it.each(['build','play'] as const)('does not use Plan request admission on %s',surface=>{
  const receipt=structuredClone(surface==='build'
    ?buildWire.proposal_wire.response.knowledge_context.receipt:playWire.response.play_context.receipt);
  const validateWork=(value:unknown):value is SurfaceNativeWorkContextV1=>
    typeof value==='object'&&value!==null&&'surface_id' in value&&value.surface_id===surface;
  expect(isSurfaceNativeReceipt(receipt,validateWork)).toBe(true);
  Object.assign(receipt,{assembled_input:structuredClone(openingWire.context.receipt.assembled_input)});
  expect(isSurfaceNativeReceipt(receipt,validateWork)).toBe(false);
});

it('accepts a source-grounded Build PDF claim only for its World',()=>{
  const {receipt,completion}=authoredContext();
  const scope={managed_world_id:receipt.work_context.source_basis.world_id,native_world_id:'native',
    binding_version:1,revision_id:'rev:pdf',scope_mode:'world',campaign_id:null};
  const answer={...completion,answer_context_status:'source_grounded',native_body_citations:[],
    native_clause_citations:[],native_assertion_citations:[],saved_source_citations:[],
    answer_segments:[{kind:'statblock_pdf_claim',text:'Hit Points 207',scope,
      assertion_id:'assertion:fixture',evidence_ref_id:'pdf-region:fixture'}]};
  expect(isSurfaceNativeCompletion(answer,receipt as SurfaceNativeContextReceiptV1)).toBe(true);
  scope.managed_world_id='foreign';
  expect(isSurfaceNativeCompletion(answer,receipt as SurfaceNativeContextReceiptV1)).toBe(false);
});

it('accepts an inert Build lore draft and rejects a writer-owned duplicate body', () => {
  const c = authoredContext();
  const draft = {
    kind: 'lore_page',
    destination: {instruction: 'Create a blank page for Rowan.', title: 'Rowan'},
  };
  const answer = {
    ...c.completion,
    answer_context_status: 'discussion',
    answer_segments: [],
    collaboration: draft,
    saved_source_citations: [],
    native_body_citations: [],
    native_clause_citations: [],
    native_assertion_citations: [],
  };
  const receipt = c.receipt as SurfaceNativeContextReceiptV1;
  expect(isSurfaceNativeCompletion(answer, receipt)).toBe(true);
  expect(isSurfaceNativeCompletion(
    {...answer, collaboration: {...draft, markdown: 'Uncited prose'}}, receipt,
  )).toBe(false);
});


it.each(['valid','missing','foreign-epoch','bad-receipt','wrong-producer','wrong-match','extra-match'])(
  'checks deferred Build receipt and exact citation membership: %s', mutation=>{
    const c=authoredContext(), r=c.receipt, answer=c.completion;
    const membership={
      context_receipt_sha256:r.context_receipt_sha256,
      producing_provider_attempt_id:answer.producing_provider_attempt_id,
      statements:answer.native_clause_citations.map(cite=>[cite.statement_id,cite.campaign_id]),
      assertions:answer.native_assertion_citations.map(cite=>[cite.assertion_id,cite.assertion_sha256]),
    };
    const authority=structuredClone(r.native_query.authority);
    const pending={
      ...r,
      native_query:{schema:'dmb_native_build_query_pending_v1',authority,question:r.native_query.question},
      assembled_input:{...r.assembled_input,assembler_version:'native_build_semantic_initial_v2'},
    };
    if(mutation==='foreign-epoch')authority.acquisition_epoch++;
    if(mutation==='bad-receipt')membership.context_receipt_sha256='f'.repeat(64);
    if(mutation==='wrong-producer')membership.producing_provider_attempt_id='00000000-0000-4000-8000-000000000001';
    if(mutation==='wrong-match')membership.assertions[0]![0]='foreign';
    if(mutation==='extra-match')membership.assertions.push(['extra','f'.repeat(64)]);
    const valid=isSurfaceNativeReceipt(pending,buildWork)
      &&isSurfaceNativeCompletion(answer,pending,mutation==='missing'?undefined:membership);
    expect(valid).toBe(mutation==='valid');
  },
);

// Actual projector output from the pending sixty-turn SDK/completion boundary fixture.
import pendingBuild from '../test/pending-build-page-api.json';
import {isBuildPendingReceipt,isBuildPendingContext} from './surfaceNativeProtocol';
it('accepts the distinct pending Build draft API projection without source authority',()=>{
  expect(isBuildPendingContext(pendingBuild,buildWork,()=>true)).toBe(true);
  expect(isSurfaceNativeReceipt(pendingBuild.receipt,buildWork)).toBe(false);
  expect(isBuildPendingContext(pendingBuild,work,()=>true)).toBe(false);
});
it.each(['world','binding','head','pointer','assembler','authority','surface','root','null','execution','citation','extra'])(
  'rejects invalid pending Build observation/completion: %s',mutation=>{
    const c=structuredClone(pendingBuild) as any;
    if(mutation==='world')c.receipt.source_observation.managed_world_id='foreign';
    if(mutation==='binding')c.receipt.source_observation.binding={managed_world_id:'foreign',native_world_id:'native',binding_version:1,provisioning_id:null};
    if(mutation==='head')c.receipt.source_observation.observed_head_revision_id='unbound-head';
    if(mutation==='pointer')c.receipt.conversation_observation.pointer_revision=true;
    if(mutation==='assembler')c.receipt.assembled_input.assembler_version='native_build_semantic_initial_v2';
    if(mutation==='authority')c.receipt.source_authority={};
    if(mutation==='surface')c.completion.surface_id='plan';
    if(mutation==='root')c.completion.context_receipt_sha256='0'.repeat(64);
    if(mutation==='null')c.completion=null;
    if(mutation==='execution')c.execution=null;
    if(mutation==='citation')c.completion.native_clause_citations=[{}];
    if(mutation==='extra')c.deferred_build_citations={};
    expect(isBuildPendingContext(c,buildWork,()=>true,true)).toBe(false);
});
it('permits only unfinished history without a pending completion',()=>{
  const c={...pendingBuild,completion:null,execution:null};
  expect(isBuildPendingContext(c,buildWork,()=>true)).toBe(false);
  expect(isBuildPendingContext(c,buildWork,()=>true,true)).toBe(true);
  expect(isBuildPendingReceipt(pendingBuild.receipt,buildWork)).toBe(true);
});

const observedCitationCases = ['valid','missing','root','producer','assertion','extra','revision','native-world',
  'deferred','deferred-missing-revision','deferred-foreign-revision'];
it.each(observedCitationCases.flatMap(mutation => ([['historical',mutation],['shared',mutation]] as const)))(
  'binds %s Build Graph citations to the settled membership and captured scope: %s', (format,mutation)=>{
    const original=authoredContext(), r=original.receipt, answer=original.completion;
    const c=structuredClone(pendingBuild) as any;
    c.receipt.context_receipt_sha256=r.context_receipt_sha256;
    c.receipt.provenance_sha256=r.provenance_sha256;
    c.receipt.work_context=r.work_context;
    const authority=r.native_query.authority;
    c.receipt.source_observation={schema:'dmb_build_source_observation_v1',managed_world_id:authority.managed_world_id,
      binding:{managed_world_id:authority.managed_world_id,native_world_id:authority.native_world_id,
        binding_version:authority.binding_version,provisioning_id:authority.provisioning_id??null},
      requested_revision_id:authority.revision_id,observed_head_revision_id:authority.revision_id};
    c.completion=answer;
    c.deferred_build_citations={context_receipt_sha256:r.context_receipt_sha256,
      producing_provider_attempt_id:answer.producing_provider_attempt_id,
      statements:answer.native_clause_citations.map(cite=>[cite.statement_id,cite.campaign_id]),
      assertions:answer.native_assertion_citations.map(cite=>[cite.assertion_id,cite.assertion_sha256])};
    if(mutation.startsWith('deferred')) {
      Object.assign(c.receipt.source_observation, {
        requested_revision_id: null, observed_head_revision_id: null, deferred_head: true,
      });
      if (mutation !== 'deferred-missing-revision') {
        c.deferred_build_citations.settled_revision_id =
          mutation === 'deferred-foreign-revision' ? 'foreign' : authority.revision_id;
      }
    }
    if(mutation==='missing')delete c.deferred_build_citations;
    if(mutation==='root')c.deferred_build_citations.context_receipt_sha256='f'.repeat(64);
    if(mutation==='producer')c.deferred_build_citations.producing_provider_attempt_id='00000000-0000-4000-8000-000000000001';
    if(mutation==='assertion')c.deferred_build_citations.assertions[0][0]='foreign';
    if(mutation==='extra')c.deferred_build_citations.assertions.push(['extra','f'.repeat(64)]);
    if(mutation==='revision')c.receipt.source_observation.requested_revision_id='foreign';
    if(mutation==='native-world')c.receipt.source_observation.binding.native_world_id='foreign';
    const valid = ['valid', 'deferred'].includes(mutation);
    if (format === 'historical') {
      expect(isBuildPendingContext(c,buildWork,()=>true)).toBe(valid);
    } else {
      c.schema = 'dmb_agent_surface_native_context_response_v1';
      c.receipt.schema = 'dmb_surface_native_context_receipt_v1';
      c.receipt.source_authority = c.receipt.source_observation;
      c.receipt.native_query = {schema:'dmb_native_build_request_query_v1', question:'What happened?',
        conversation_observation:c.receipt.conversation_observation};
      delete c.receipt.source_observation;
      delete c.receipt.conversation_observation;
      expect(isSurfaceNativeContext(c,buildWork,()=>true,true)).toBe(valid);
      if (valid) {
        c.completion = null;
        c.execution = null;
        delete c.deferred_build_citations;
        expect(isSurfaceNativeContext(c,buildWork,()=>true,true)).toBe(true);
        c.receipt.native_query.conversation_observation.pointer_revision = -1;
        expect(isSurfaceNativeContext(c,buildWork,()=>true,true)).toBe(false);
      }
    }
  },
);

it.each(['bound', 'foreign-receipt', 'unexpected-citations'])(
  'checks pending page proposal membership: %s', mode => {
    const context = {
      ...structuredClone(pendingBuild),
      completion: {
        schema: 'dmb_build_authoring_completion_v1',
        context_receipt_sha256: mode === 'foreign-receipt'
          ? '0'.repeat(64) : pendingBuild.receipt.context_receipt_sha256,
        answer_basis: 'prepared_page_proposal',
        answer_context_status: 'proposal_ready',
        answer_segments: [{
          kind: 'connective',
          text: 'A preview is ready. Review it before inserting it into the page. Nothing has been saved or published.',
        }],
        citation_map: null,
        action_id: '11111111-1111-4111-8111-111111111111',
        provider_attempt_id: '22222222-2222-4222-8222-222222222222',
        reservation_sha256: 'a'.repeat(64),
        proposal_result_sha256: 'b'.repeat(64),
        envelope_sha256: 'c'.repeat(64),
      },
      ...(mode === 'unexpected-citations' ? {deferred_build_citations: {}} : {}),
    };
    expect(isBuildPendingContext(context, buildWork, () => true)).toBe(mode === 'bound');
  },
);

it.each(['bound', 'foreign-receipt', 'unexpected-citations'])(
  'checks pending image review completion: %s', mode => {
    const context = {
      ...structuredClone(pendingBuild),
      completion: {
        schema: 'dmb_build_image_move_completion_v1',
        context_receipt_sha256: mode === 'foreign-receipt'
          ? '0'.repeat(64) : pendingBuild.receipt.context_receipt_sha256,
        disposition: 'ready',
        action_id: '11111111-1111-4111-8111-111111111111',
        placement_sha256: 'a'.repeat(64),
      },
      ...(mode === 'unexpected-citations' ? {deferred_build_citations: {}} : {}),
    };
    expect(isBuildPendingContext(context, buildWork, () => true)).toBe(mode === 'bound');
  },
);
it('accepts a pending Plan no-Graph proposal without invented citation membership',()=>{
  const c=structuredClone(openingWire.context);
  const pending={schema:'dmb_native_plan_graph_query_pending_v1',authority:c.receipt.native_query.authority,question:c.receipt.native_query.question};
  const answer={...c.completion!,answer_context_status:'creative_proposal',
    answer_segments:[{kind:'proposal',label:'invented_idea',text:'A quiet harbor.'}],
    native_clause_citations:[],native_assertion_citations:[],native_body_citations:[]};
  expect(isSurfaceNativeContext({...c,receipt:{...c.receipt,native_query:pending},completion:answer},work,()=>true)).toBe(true);
});

it.each(['exact','missing','foreign-revision','wrong-attempt','unwitnessed','duplicate'] as const)(
  'binds a pending Plan assertion to exact settled Graph membership: %s', mutation => {
    const ctx = context();
    const cite = ctx.completion.native_assertion_citations[0]!;
    const receipt = {...ctx.receipt,
      source_authority:{schema:'dmb_native_plan_source_pending_v1',managed_world_id:cite.managed_world_id},
      native_query:{schema:'dmb_native_plan_graph_query_pending_v1',question:ctx.receipt.native_query.question},
      assembled_input:openingWire.context.receipt.assembled_input};
    const member = [cite.assertion_id,cite.assertion_sha256];
    const settled = {context_receipt_sha256:receipt.context_receipt_sha256,
      producing_provider_attempt_id:cite.provider_attempt_id, managed_world_id:cite.managed_world_id,
      native_world_id:cite.native_world_id, settled_revision_id:cite.read_revision_id,
      statements:[], assertions:[member]};
    if (mutation === 'foreign-revision') settled.settled_revision_id = 'rev:foreign';
    if (mutation === 'wrong-attempt') settled.producing_provider_attempt_id = '11111111-1111-4111-8111-111111111111';
    if (mutation === 'unwitnessed') settled.assertions.push(['other-assertion','0'.repeat(64)]);
    if (mutation === 'duplicate') settled.assertions.push(member);
    expect(isSurfaceNativeContext({...ctx,receipt,...(mutation==='missing'?{}:{settled_world_graph:settled})},
      work,()=>true)).toBe(mutation==='exact');
  },
);

it.each(['valid', 'wrong-world', 'unexpected-authority', 'extra-key', 'wrong-surface', 'wrong-assembler'])(
  'binds the deferred Plan source receipt without granting Graph authority: %s', mutation => {
    const receipt = structuredClone(openingWire.context.receipt);
    const { native_query: query, work_context: scope } = receipt;
    const pending = {...receipt,
      source_authority: {schema:'dmb_native_plan_source_pending_v1', managed_world_id:scope.plan_basis.world_id},
      native_query: {schema:'dmb_native_plan_graph_query_pending_v1', question:query.question},
    };
    if (mutation === 'wrong-world') pending.source_authority.managed_world_id = 'foreign';
    if (mutation === 'unexpected-authority') Object.assign(pending.native_query, {authority:query.authority});
    if (mutation === 'extra-key') Object.assign(pending.source_authority, {revision_id:'invented'});
    if (mutation === 'wrong-surface') Object.assign(pending, {work_context:playWire.response.play_context.receipt.work_context});
    if (mutation === 'wrong-assembler') Object.assign(pending, {assembled_input:playWire.response.play_context.receipt.assembled_input});
    expect(isSurfaceNativeReceipt(pending, (value):value is SurfaceNativeWorkContextV1 =>
      typeof value === 'object' && value !== null && 'surface_id' in value)).toBe(mutation === 'valid');
  },
);

it.each(['valid','wrong-question','foreign-receipt','foreign-surface','wrong-query','extra','citation'])('validates host uncertainty clarification without claims: %s', mutation=>{
  const c=structuredClone(openingWire.context), q=c.receipt.native_query;
  const pending={schema:'dmb_native_plan_graph_query_pending_v1',authority:q.authority,question:q.question};
  const completion={schema:'dmb_plan_graph_need_clarification_v1',surface_id:'plan',
    context_receipt_sha256:c.receipt.context_receipt_sha256,observation_event_id:'11111111-1111-4111-8111-111111111111',
    answer_context_status:'discussion',answer_segments:[{kind:'clarification',text:'What context would you like me to use for this request?'}]};
  if(mutation==='wrong-question')completion.answer_segments[0]!.text='May I search your World?';
  if(mutation==='foreign-receipt')completion.context_receipt_sha256='0'.repeat(64);
  if(mutation==='foreign-surface')completion.surface_id='build';
  if(mutation==='wrong-query')Object.assign(pending,{schema:'dmb_native_build_query_pending_v1'});
  if(mutation==='extra')Object.assign(completion,{other:'untrusted'});
  if(mutation==='citation')Object.assign(completion,{native_assertion_citations:[{}]});
  expect(isSurfaceNativeContext({...c,receipt:{...c.receipt,native_query:pending},completion},work,()=>true)).toBe(mutation==='valid');
});

it.each(['bound', 'foreign-receipt', 'unexpected-citations'])(
  'checks pending image direction completion: %s', mode => {
    const context = {
      ...structuredClone(pendingBuild),
      completion: {
        schema: 'dmb_build_image_preparation_completion_v1',
        context_receipt_sha256: mode === 'foreign-receipt'
          ? '0'.repeat(64) : pendingBuild.receipt.context_receipt_sha256,
        answer_basis: 'prepared_image_direction',
        answer_context_status: 'image_preparation_ready',
        answer_segments: [{
          kind: 'connective',
          text: 'Your image prompt is ready in Image Studio. Review it before generating. Nothing has been generated, inserted or saved.',
        }],
        citation_map: null,
        action_id: '11111111-1111-4111-8111-111111111111',
        provider_attempt_id: '22222222-2222-4222-8222-222222222222',
        reservation_sha256: 'a'.repeat(64),
        preparation_result_sha256: 'b'.repeat(64),
        envelope_sha256: 'c'.repeat(64),
      },
      ...(mode === 'unexpected-citations' ? {deferred_build_citations: {}} : {}),
    };
    expect(isBuildPendingContext(context, buildWork, () => true)).toBe(mode === 'bound');
  },
);

it.each(['bound', 'equivalent-draft', 'foreign-page', 'malformed-draft', 'different-saved-hash', 'extra-citations', 'different-receipt', 'different-pointer'])(
  'checks pending generated image placement: %s', mode => {
    const c = structuredClone(pendingBuild);
    c.receipt.conversation_observation.pointer_revision = 1;
    const saved = c.receipt.work_context.source_basis;
    const placement = {
      basis: {...saved, draft_sha256: saved.content_sha256, editor_sha256: 'a'.repeat(64),
        caret: 1, draft_generation: 0, selection_generation: 0},
      boundary: {schema: 'dmb_build_prose_boundary_target_v1', catalog_sha256: 'b'.repeat(64),
        alias: 'passage1:insert_after', operation: 'insert_after', from: 20, to: 20, before_text_sha256: 'c'.repeat(64)},
      asset_id: '11111111-1111-4111-8111-111111111111', alt: 'A copper roof',
      anchor_text: 'The roof is copper.', ...c.receipt.conversation_observation,
    };
    if (mode === 'different-pointer') placement.pointer_revision++;
    if (mode === 'foreign-page') placement.basis.document_id = 'other-page';
    if (mode === 'equivalent-draft') placement.basis.draft_sha256 = '0'.repeat(64);
    if (mode === 'malformed-draft') placement.basis.draft_sha256 = 'invalid';
    if (mode === 'different-saved-hash') placement.basis.content_sha256 = '0'.repeat(64);
    const completion = {
      schema: 'dmb_build_generated_image_completion_v1',
      context_receipt_sha256: mode === 'different-receipt' ? '0'.repeat(64) : c.receipt.context_receipt_sha256,
      disposition: 'ready',
      placement,
    };
    const input = {...c, completion, ...(mode === 'extra-citations' ? {deferred_build_citations: {}} : {})};
    expect(isBuildPendingContext(input, buildWork, () => true)).toBe(mode === 'bound' || mode === 'equivalent-draft');
  },
);

it('preserves a final saved Build revision offer on delivery and reload without a second proposal', () => {
  const c=authoredContext();
  const receipt=c.receipt as SurfaceNativeContextReceiptV1;
  const offer={kind:'revision_offer',text:'Change the fare?',author_quote:'a memory',basis_quote:'coins'};
  const answer={...c.completion,answer_context_status:'discussion',answer_segments:[offer],
    saved_source_citations:[],native_body_citations:[],native_clause_citations:[],native_assertion_citations:[]};
  expect(isSurfaceNativeCompletion(answer,receipt)).toBe(true);
  expect(isSurfaceNativeCompletion(structuredClone(answer),receipt)).toBe(true);
  for (const invalid of [{answer_segments:[offer,offer]}, {answer_segments:[{...offer,basis_quote:''}]},
      {collaboration:{kind:'questions',questions:[{text:'Where?',options:null}]}}]) {
    expect(isSurfaceNativeCompletion({...answer,...invalid},receipt)).toBe(false);
  }
});

it('restores a Prep revision reply without granting Graph or editing authority', () => {
  const c=structuredClone(openingWire.context);
  const receipt={...c.receipt,
    source_authority:{schema:'dmb_native_plan_source_pending_v1',managed_world_id:c.receipt.work_context.plan_basis.world_id},
    native_query:{schema:'dmb_native_plan_graph_query_pending_v1',question:'Do it.'}};
  const segment={kind:'discussion',text:'Saved the revised passage.\n\nThe bell hung beneath the arch.'};
  const completion={...c.completion,answer_context_status:'discussion',answer_segments:[segment],
    saved_source_citations:[],native_body_citations:[],native_clause_citations:[],native_assertion_citations:[]};
  const valid=(changes:object={})=>isSurfaceNativeContext({...c,receipt,completion:{...completion,...changes}},work,()=>true);
  expect(valid()).toBe(true);
  expect(valid({answer_segments:[{kind:'discussion',text:'Which passage do you mean?'}]})).toBe(true);
  expect(valid({context_receipt_sha256:'0'.repeat(64)})).toBe(false);
  expect(valid({answer_segments:[{...segment,document_id:'foreign'}]})).toBe(false);
  expect(valid({answer_segments:[{...segment,kind:'source_passage_claim'}]})).toBe(false);
  expect(valid({answer_context_status:'graph_grounded'})).toBe(false);
  expect(isSurfaceNativeContext({...c,completion},work,()=>true)).toBe(false);
});

it('binds a Prep offer to the correction and keeps the proposal separate from a save', () => {
  const c=structuredClone(openingWire.context);
  const receipt={...c.receipt,
    source_authority:{schema:'dmb_native_plan_source_pending_v1',managed_world_id:c.receipt.work_context.plan_basis.world_id},
    native_query:{schema:'dmb_native_plan_graph_query_pending_v1',question:'Correction: they heard three bells.'}};
  const offer={kind:'revision_offer',text:'Revise the account?',author_quote:'they heard three bells',basis_quote:'the guard'};
  const completion={...c.completion,answer_context_status:'discussion',answer_segments:[offer],
    saved_source_citations:[],native_body_citations:[],native_clause_citations:[],native_assertion_citations:[]};
  const valid=(segments:object[])=>isSurfaceNativeContext({...c,receipt,completion:{...completion,answer_segments:segments}},work,()=>true,true);
  expect(valid([offer])).toBe(true);
  expect(valid([{...offer,author_quote:'four bells'}])).toBe(false);
  expect(valid([{...offer,basis_quote:''}])).toBe(false);
  expect(valid([{...offer,document_id:'unknown'}])).toBe(false);
  expect(valid([offer,offer])).toBe(false);
  expect(valid([{kind:'discussion',text:'I understand the correction.'},offer])).toBe(true);
  const unavailable={...c,completion,receipt:{...c.receipt,native_query:{
    schema:'dmb_native_plan_query_unavailable_v1',managed_world_id:c.receipt.work_context.plan_basis.world_id,
    reason:'native_graph_head_unavailable'}}};
  expect(isSurfaceNativeContext(unavailable,work,()=>true,true,receipt.native_query.question)).toBe(true);
  expect(isSurfaceNativeContext(unavailable,work,()=>true,true,'A different request')).toBe(false);
  expect(isSurfaceNativeContext(unavailable,work,()=>true,true)).toBe(false);
});

it('restores a source correction in Run without admitting scene edits or unsupported claims', () => {
  const c=structuredClone(playWire.response.play_context);
  const work=(v:unknown):v is SurfaceNativeWorkContextV1=>typeof v==='object'&&v!==null&&'surface_id' in v&&v.surface_id==='play';
  const pending={schema:'dmb_native_play_world_pending_v1',question:'Do it.',
    managed_world_id:c.receipt.work_context.play_basis.world_id};
  const receipt={...c.receipt,source_authority:pending,native_query:pending};
  const segment={kind:'discussion',text:'Saved the revised passage.'};
  const completion={...c.completion,answer_context_status:'discussion',answer_segments:[segment],
    saved_source_citations:[],native_body_citations:[],native_clause_citations:[],native_assertion_citations:[]};
  const valid=(changes:object={})=>isSurfaceNativeContext({...c,receipt,completion:{...completion,...changes}},work,()=>true);
  expect(valid()).toBe(true);
  const offer={kind:'revision_offer',text:'Revise the account?',author_quote:'Do it.',basis_quote:'the guard'};
  expect(valid({answer_segments:[offer]})).toBe(true);
  expect(valid({answer_segments:[{...offer,author_quote:'another request'}]})).toBe(false);
  expect(valid({answer_segments:[segment,offer]})).toBe(true);
  expect(valid({answer_segments:[offer,segment]})).toBe(false);
  expect(valid({answer_segments:[offer],collaboration:{kind:'proposal'}})).toBe(false);
  expect(valid({answer_segments:[{...segment,document_id:'foreign'}]})).toBe(false);
  expect(valid({answer_segments:[{...segment,kind:'source_passage_claim'}]})).toBe(false);
  expect(valid({answer_context_status:'graph_grounded'})).toBe(false);
  expect(valid({collaboration:{kind:'proposal'}})).toBe(false);
  expect(isSurfaceNativeContext({...c,completion},work,()=>true)).toBe(false);
});

it('accepts scene dialogue with a bound excerpt only for a Plan follow-up', () => {
  const c=structuredClone(openingWire.context);
  const basis=c.receipt.work_context.plan_basis;
  const receipt={...c.receipt,
    source_authority:{schema:'dmb_native_plan_source_pending_v1',managed_world_id:basis.world_id},
    native_query:{schema:'dmb_native_plan_graph_query_pending_v1',question:'What marks the landing?'},
    assembled_input:{...c.receipt.assembled_input,dialogue_sha256:'a'.repeat(64)}};
  const excerpt={kind:'authored_excerpt',text:'A lantern.',source_handle:'scene',source_kind:'plan',
    source_name:'Landing',object_id:basis.document_id,revision:basis.work_revision_id,
    body_sha256:basis.content_sha256,owner_sha256:basis.content_sha256,block_handle:'b'+'1'.repeat(64),
    partition_version:'markdown_source_blocks_v1',byte_start:0,byte_end:10,block_sha256:'1'.repeat(64),entry_identity:null};
  const discussion={kind:'discussion',text:'The lantern marks the landing.'};
  const valid=(segments:object[],history=true)=>isSurfaceNativeContext({...c,receipt,completion:{
    ...c.completion,answer_context_status:'authored_grounded',answer_segments:segments,
    saved_source_citations:[],native_body_citations:[],native_clause_citations:[],native_assertion_citations:[],
  }},work,()=>true,history);
  expect(valid([excerpt,discussion])).toBe(true);
  expect(valid([excerpt,discussion],false)).toBe(true);
  const offer={kind:'revision_offer',text:'Change this?',author_quote:'the landing',basis_quote:'A lantern.'};
  expect(valid([excerpt,discussion,offer])).toBe(true);
  expect(valid([excerpt,offer,discussion])).toBe(false);
  expect(valid([{...excerpt,revision:'foreign'},discussion])).toBe(false);
  expect(valid([excerpt,{...discussion,kind:'source_passage_claim'}])).toBe(false);
  expect(valid([excerpt,{...discussion,document_id:'foreign'}])).toBe(false);
  const idea={kind:'proposal',label:'invented_idea',text:'The lantern could be a lure.'};
  expect(valid([excerpt,discussion,idea])).toBe(true);
  expect(valid([excerpt,discussion,{...idea,label:'unrecognized'}])).toBe(false);
  expect(valid([excerpt,discussion,{...idea,label:['invented_idea']}])).toBe(false);
  expect(valid([excerpt,discussion,{...idea,document_id:'foreign'}])).toBe(false);
  expect(valid([excerpt,discussion,idea],false)).toBe(true);
  receipt.assembled_input.dialogue_sha256='4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945';
  expect(valid([excerpt,discussion])).toBe(false);
  expect(valid([excerpt,discussion,idea])).toBe(false);
});
