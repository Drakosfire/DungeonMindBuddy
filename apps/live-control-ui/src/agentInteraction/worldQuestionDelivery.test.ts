import {LiveApiError} from '../api/liveApi';
import {isConversationBaseline} from './conversationAdmission';
import {pendingTurnSlotLock} from './pendingTurnSlot';
import {createTestLocks} from '../combat/testLocks';
import {act, renderHook} from '@testing-library/react';
import {useConversationRecovery} from './useConversationRecovery';
import sharedPlan from '../test/surface-native-http.json';
import {beforeEach, afterEach, expect, it, vi} from 'vitest';
import {webcrypto} from 'node:crypto';
import {continueWorldTurn, postWorldQuestion} from '../api/worldTurnApi';
import {getWorldTurnOutcome} from '../api/liveApi';
import {storedQuestion, checkedWorldReply, deliverWorldQuestion, recoverWorldQuestion, forgetWorldQuestion} from './worldQuestionDelivery';
vi.mock('../api/liveApi', async () => ({getWorldTurnOutcome: vi.fn(), LiveApiError: (await import('../api/liveTransport')).LiveApiError}));
vi.mock('../api/worldTurnApi', () => ({continueWorldTurn:vi.fn(), postWorldQuestion: vi.fn()}));
beforeEach(() => {
  vi.stubGlobal('crypto', webcrypto);
  vi.stubGlobal('navigator', {locks: {request: (_: string, __: unknown, run: () => void) => run()}});
});
afterEach(() => {vi.unstubAllGlobals(); vi.resetAllMocks(); localStorage.clear();});

import {canonical} from '../shared/sourcePassageProtocol';
import {nativeTextDigest} from '../shared/nativeStatementAnswerProtocol';
import type {WorldQuestionRequest} from '../api/types';

const world = 'managed';
const conversation = '8e9cf234-c229-446a-896b-1bdc485399bd';
const id = 'a64d29cb-cc81-422c-a907-4cb8c9310771';
const request: WorldQuestionRequest = {
  schema:'dmb_agent_turn_request_v1', client_thread_id:'thread', turn_id:'turn',
  conversation_baseline:{expected_active_conversation_id:conversation,expected_pointer_revision:1,observed_reply_id:id},
  surface:{surface_id:'build',instance_id:'empty'},owner_scope:{kind:'world',world_id:world},
  primary_work:null, client_work_state:'new_unsaved', graph_selection:null, message:'Who lives here?',
  graph_request:{mode:'world', world_id:world, campaign_id:null,revision_pin:null,
    focus:{kind:'none',campaign_id:null,session_id:null}},
};

function observe(command:WorldQuestionRequest, durable:string, status:string, graph_write=false) {
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({
    status, world_id:world, surface_id:command.surface.surface_id, surface_instance_id:command.surface.instance_id,
    turn_id:durable, client_turn_id:command.turn_id, conversation_id:conversation, revision:2, graph_write,
  });
}

async function terminal(surface: 'build'|'plan', question = request.message) {
  const pending = {schema:'dmb_native_play_world_pending_v1',managed_world_id:world,question};
  const payload = {
    schema:'dmb_surface_native_context_receipt_v1',receipt_serializer_version:'canonical-json-utf8-v1',
    provenance_sha256:'a'.repeat(64),work_context:{surface_id:'world',origin_surface_id:surface,world_id:world},
    source_authority:pending, native_query:pending,
    assembled_input:{assembler_version:'surface_native_initial_v1',provider_model_name:'jev',provider_model_version:'1',
      tokenizer_name:'utf8_json_bytes_plus_64_per_node_v1',tokenizer_version:'v1',provider_envelope_input_tokens:100,
      output_token_reserve:0,context_window_limit:null,included_history:[],assembled_input_sha256:'b'.repeat(64)},
  };
  const context_receipt_sha256 = await nativeTextDigest(canonical(payload));
  const text = 'I could not find evidence in this World.';
  return {
    schema:'dmb_agent_turn_response_v2',client_thread_id:'thread',turn_id:'turn',
    conversation:{conversation_id:conversation,client_thread_id:'thread',turn_id:'turn'},
    owner_scope:{status:'resolved',kind:'world',owner_id:world},
    surface:{surface_id:surface,instance_id:'empty',status:'resolved'},
    primary_work:{status:'absent'},client_work_state_reported:'new_unsaved',answer:{status:'ok',text},
    plan_context:{schema:'dmb_agent_surface_native_context_response_v1',delivery_replay:false,
      receipt:{...payload,context_receipt_sha256},
      execution:{schema:'dmb_agent_plan_world_graph_execution_projection_v1',claimability:'completed',
        authorization_state:'response_received',automatic_redispatch:false},
      completion:{schema:'dmb_surface_native_completion_v1',surface_id:surface,context_receipt_sha256,
        producing_provider_attempt_id:id,answer_basis:'mixed_evidence',answer_context_status:'discussion',
        answer_segments:[{kind:'discussion',text}],collaboration:null,saved_source_citations:[],
        native_body_citations:[],native_clause_citations:[],native_assertion_citations:[]}},
  };
}

it.each(['build','plan'] as const)('validates a %s terminal before releasing the slot', async surface => {
  const req = {...request,surface:{...request.surface,surface_id:surface}};
  const reply = await terminal(surface);
  vi.mocked(postWorldQuestion).mockResolvedValue(reply);
  expect(await deliverWorldQuestion('gm', req, vi.fn())).toMatchObject({conversationId:conversation});
  expect(localStorage.length).toBe(0);
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  for (const change of [{client_thread_id:'other'}, {conversation:{...reply.conversation,conversation_id:id}},
    {primary_work:{status:'absent',object_id:id}}, {answer:{status:'ok',text:'different'}},
    {owner_scope:{...reply.owner_scope,owner_id:'other'}}]) {
    expect(await checkedWorldReply(req,{...reply,...change})).toBeNull();
  }
  reply.plan_context.receipt.provenance_sha256 = 'c'.repeat(64);
  expect(await checkedWorldReply(req,reply)).toBeNull();
});

it.each(['build','plan'] as const)('binds deferred World Graph replies on %s to the original question and settlement', async surface => {
  const req = {...request, surface:{...request.surface,surface_id:surface}};
  expect(await checkedWorldReply(req, await terminal(surface, 'Another question'))).toBeNull();
  const reply = await terminal(surface);
  const context = reply.plan_context;
  const {context_receipt_sha256} = context.receipt;
  const proof = sharedPlan.context.completion;
  const claim = proof.answer_segments.find(segment => segment.kind === 'native_assertion_claim')!;
  const citation = {...proof.native_assertion_citations[0]!,segment_index:0,context_receipt_sha256,
    managed_world_id:world,provider_attempt_id:id};
  const settled_world_graph = {context_receipt_sha256,producing_provider_attempt_id:id,managed_world_id:world,
    native_world_id:citation.native_world_id,settled_revision_id:citation.read_revision_id,
    statements:[],assertions:[[citation.assertion_id,citation.assertion_sha256]]};
  const completion = {...context.completion,answer_context_status:'graph_grounded',
    answer_segments:[{...claim,assertion_ids:[citation.assertion_id]}],native_assertion_citations:[citation]};
  for (const delivery_replay of [false,true]) {
    const response = {...reply,answer:{...reply.answer,text:claim.text},
      plan_context:{...context,completion,settled_world_graph,delivery_replay}};
    expect(await checkedWorldReply(req,response)).toMatchObject({answer:claim.text});
    expect(await checkedWorldReply(req,{...response,plan_context:{...response.plan_context,
      settled_world_graph:{...settled_world_graph,managed_world_id:'foreign'}}})).toBeNull();
  }
});

it('recovers a lost terminal only for its original account, World, thread and conversation', async () => {
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('offline'));
  const working_text = {title:'Log',text:'Private draft',selection:'Private',truncated:false};
  await expect(deliverWorldQuestion('gm',{...request,working_text},vi.fn())).rejects.toThrow('offline');
  expect(vi.mocked(postWorldQuestion).mock.calls[0][0].working_text).toEqual(working_text);
  expect(JSON.parse(localStorage.getItem(localStorage.key(0)!)!)).toEqual(request);
  expect(await recoverWorldQuestion('other',world)).toBeNull();
  expect(await recoverWorldQuestion('gm','other')).toBeNull();
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  const saved = {schema:'dmb_saved_turn_v1',world_id:world,conversation_id:conversation,turn_id:id,
    client_turn_id:'turn',client_thread_id:'thread',user_text:request.message,status:'completed',assistant_text:'Done',
    provenance:{world_id:world,surface_id:'build',surface_instance_id:'empty',primary_work:{resolution:'absent'}}};
  for (const change of [{client_thread_id:'other'},{conversation_id:id},{user_text:'other'}]) {
    observe(request,id,'completed');
    vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'found',saved_turn:{...saved,...change}});
    await expect(recoverWorldQuestion('gm',world)).rejects.toThrow('does not match');
  }
  observe(request,id,'completed');
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'found',saved_turn:saved});
  expect(await recoverWorldQuestion('gm',world)).toMatchObject({status:'completed',turnId:id,answer:'Done'});
  expect(getWorldTurnOutcome).toHaveBeenCalledWith(world,'turn',conversation,{statusOnly:true});
  expect(postWorldQuestion).toHaveBeenCalledTimes(1);
  expect(localStorage.length).toBe(0);
});

it('keeps uncertain delivery until explicit dismissal and preserves a newer request', async () => {
  vi.mocked(postWorldQuestion).mockResolvedValue(null);
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow('verified');
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'unseen'});
  expect(await recoverWorldQuestion('gm',world)).toEqual({status:'unseen',request});
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow('previous');
  expect(await forgetWorldQuestion('gm',request)).toBe(true);
  await expect(deliverWorldQuestion('gm',{...request,turn_id:'next'},vi.fn())).rejects.toThrow('verified');
  expect(await forgetWorldQuestion('gm',request)).toBe(false);
  expect(localStorage.length).toBe(1);
});

it('recovers an acknowledged Graph operation by its turn identity and refuses a different root', async () => {
  const command = {...request,turn_id:id,client_thread_id:id,surface:{...request.surface,instance_id:id},
    message:'Create a person named Witness and connect it to Tower as located in.'};
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('offline'));
  await expect(deliverWorldQuestion('gm', command, vi.fn())).rejects.toThrow('offline');
  const saved = {schema:'dmb_saved_turn_v1',world_id:world,conversation_id:conversation,turn_id:conversation,
    client_turn_id:id,user_text:command.message,status:'completed',assistant_text:'Created Witness.',
    graph_write_receipt:{node_id:'witness',assertion_id:'edge'},provenance:{world_id:world,surface_id:'build',
      surface_instance_id:id,primary_work:{resolution:'absent'},direct_graph_write:true,graph_write_root_turn_id:conversation}};
  for (const change of [{provenance:{...saved.provenance,graph_write_root_turn_id:id}},
    {graph_write_receipt:{node_id:'witness'}}]) {
    observe(command,conversation,'completed',true);
    vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'found',saved_turn:{...saved,...change}});
    await expect(recoverWorldQuestion('gm',world)).rejects.toThrow('Graph operation');
  }
  observe(command,conversation,'completed',true);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'found',saved_turn:saved});
  expect(await recoverWorldQuestion('gm',world)).toMatchObject({status:'completed',turnId:conversation});
  expect(postWorldQuestion).toHaveBeenCalledTimes(1);
});

it('never replays an unconfirmed Graph change', async () => {
  const command = {...request,turn_id:id,client_thread_id:id,surface:{...request.surface,instance_id:id},
    conversation_baseline:{expected_active_conversation_id:null,expected_pointer_revision:0,observed_reply_id:null}};
  vi.mocked(postWorldQuestion).mockRejectedValueOnce(new Error('offline'));
  await expect(deliverWorldQuestion('gm',command,vi.fn())).rejects.toThrow('offline');
  const saved = {
    schema:'dmb_saved_turn_v1',world_id:world,conversation_id:conversation,turn_id:conversation,revision:2,
    client_turn_id:id,user_text:command.message,status:'unconfirmed',provenance:{world_id:world,surface_id:'build',
      surface_instance_id:id,primary_work:{resolution:'absent'},direct_graph_write:true,graph_write_root_turn_id:conversation}};
  for (const change of [{status:'checking'}, {status:'running'}, {revision:3}]) {
    observe(command,conversation,'effect_uncertain',true);
    vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:'found',saved_turn:{...saved,...change}});
    expect(await recoverWorldQuestion('gm',world)).toMatchObject({status:'pending'});
  }
  observe(command,conversation,'effect_uncertain',true);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'found',saved_turn:saved});
  expect(await recoverWorldQuestion('gm',world)).toMatchObject({status:'unconfirmed'});
  expect(postWorldQuestion).toHaveBeenCalledTimes(1);
});

it('offers only fresh creative text to the draft transaction', async () => {
  const reply = await terminal('build');
  const text = 'Dusk fell.';
  const proposal = {kind:'proposal',label:'invented_idea',text};
  const limitation = {kind:'limitation',code:'partial_retrieval',text:'Partial retrieval.',question_phrase:null};
  Object.assign(reply.plan_context.completion, {answer_segments:[proposal,limitation],answer_context_status:'creative_proposal'});
  reply.answer.text = text + '\n' + limitation.text;
  expect(await checkedWorldReply(request,reply)).toMatchObject({proposal:text});
  reply.plan_context.delivery_replay=true;
  expect(await checkedWorldReply(request,reply)).toMatchObject({proposal:undefined});
});


it.each(['abandoned','expired'])('distinguishes %s ownership without a repost or receipt read',async status=>{
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow();
  observe({...request,turn_id:'wrong'},id,status);
  await expect(recoverWorldQuestion('gm',world)).rejects.toThrow('does not match');
  observe(request,id,status);
  expect(await recoverWorldQuestion('gm',world)).toEqual({status:status === 'expired' ? 'unconfirmed' : 'failed',request});
  expect(continueWorldTurn).not.toHaveBeenCalled();
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(2);
  expect(postWorldQuestion).toHaveBeenCalledTimes(1);
});

it.each([true,false])('bounds uncertain reads and keeps separate saved work moving (%s)',async savedWork=>{
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow();
  const refresh = vi.fn();
  const corr = vi.fn();
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'unseen'});
  vi.useFakeTimers();
  const busy = {current:null};
  const hook = renderHook(()=>useConversationRecovery('gm',world,refresh,null,corr,undefined,
    {key:'same conversation',busy,savedWork}));
  try {
    await act(()=>vi.advanceTimersByTimeAsync(0));
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
    Object.assign(navigator,{onLine:false});
    act(()=>{window.dispatchEvent(new Event('offline'));});
    await act(()=>vi.advanceTimersByTimeAsync(60000));
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
    Object.assign(navigator,{onLine:true});
    await act(async()=>{window.dispatchEvent(new Event('online'));});
    for (let i=0;i<15;i++) await act(()=>vi.advanceTimersByTimeAsync(16000));
    expect(hook.result.current.paused).toBe(true);
    // One initial read plus twelve checks including the reconnect.
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(13);
    expect(refresh).toHaveBeenCalledTimes(savedWork ? 12 : 0);
    expect(hook.result.current.historyPaused).toBe(savedWork);
    expect(postWorldQuestion).toHaveBeenCalledTimes(1);
    expect(localStorage.length).toBe(1);
  } finally {hook.unmount(); vi.useRealTimers();}
});

it('ignores a late response after account change and coalesces overlapping checks',async()=>{
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow();
  let finish!: (response:unknown)=>void;
  vi.mocked(getWorldTurnOutcome).mockReturnValueOnce(new Promise(resolve=>{finish=resolve;}));
  const refresh=vi.fn(), corr=vi.fn();
  const hook=renderHook((user:string)=>useConversationRecovery(user,world,refresh,null,corr),{initialProps:'gm'});
  await act(async()=>{void hook.result.current.check();void hook.result.current.check();});
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
  await act(async()=>{hook.rerender('other');});
  await act(async()=>{finish({status:'unseen'});});
  expect(hook.result.current.pending).toBeNull();
  expect(refresh).not.toHaveBeenCalled();
  expect(localStorage.length).toBe(1);
  hook.unmount();
});

it('leaves a peer live stream alone and ignores a late dismissal failure after sign out',async()=>{
  const key='dmb:world-question:v1:gm:managed';
  const refresh=vi.fn(), corr=vi.fn();
  const hook=renderHook((user:string)=>useConversationRecovery(user,world,refresh,null,corr),{initialProps:'gm'});
  await act(async()=>{});
  const bytes=JSON.stringify(request);
  let release!:()=>void;
  const live=new Promise<void>(resolve=>{release=resolve;});
  const normal=navigator;
  vi.stubGlobal('navigator',{locks:{request:()=>live}});
  localStorage.setItem(key,bytes);
  await act(async()=>{window.dispatchEvent(new StorageEvent('storage',{key,newValue:bytes}));});
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  vi.stubGlobal('navigator',normal);
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:'unseen'});
  await act(async()=>{release();});
  expect(getWorldTurnOutcome).toHaveBeenCalledTimes(1);
  expect(postWorldQuestion).not.toHaveBeenCalled();
  localStorage.setItem(key,'broken');
  await act(async()=>{await hook.result.current.check();});
  expect(hook.result.current.pending).toMatchObject({status:'unreadable'});
  let reject!: ()=>void;
  vi.stubGlobal('navigator',{locks:{request:()=>new Promise((_,fail)=>{reject=()=>fail(new Error('lost lock'));})}});
  const dismissed=hook.result.current.dismiss();
  await act(async()=>{hook.rerender('other');});
  await act(async()=>{reject();await dismissed;});
  expect(hook.result.current.pending).toBeNull();
  expect(refresh).not.toHaveBeenCalled();
  hook.unmount();
});

it('keeps separate conversations ordered and releases only the abandoned question',async()=>{
  const other='33333333-3333-4333-8333-333333333333';
  const second={...request,turn_id:'second',conversation_baseline:{expected_active_conversation_id:other,expected_pointer_revision:2,observed_reply_id:null}};
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow('lost');
  await expect(deliverWorldQuestion('gm',second,vi.fn())).rejects.toThrow('lost');
  await expect(deliverWorldQuestion('gm',{...second,turn_id:'third'},vi.fn())).rejects.toThrow('previous');
  expect(postWorldQuestion).toHaveBeenCalledTimes(2);
  expect(localStorage.length).toBe(2);
  observe(request,id,'abandoned');
  const refresh=vi.fn(), corr=vi.fn();
  const first={conversation,revision:3};
  const hook=renderHook((scope:typeof first)=>useConversationRecovery('gm',world,refresh,null,corr,scope),{initialProps:first});
  await act(async()=>{});
  expect(hook.result.current.blocking).toBe(false);
  expect(hook.result.current.pending).toMatchObject({status:'failed',request});
  expect(storedQuestion('gm',world,first)).toBeNull();
  expect(localStorage.length).toBe(1);
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:'unseen'});
  await act(async()=>{hook.rerender({conversation:other,revision:4});});
  expect(hook.result.current.blocking).toBe(true);
  expect(hook.result.current.pending).toMatchObject({status:'unseen',request:second});
  expect(postWorldQuestion).toHaveBeenCalledTimes(2);
  hook.unmount();
});

it('recognizes a first turn by its original empty pointer or its assigned history instance',async()=>{
  const first={...request,conversation_baseline:{expected_active_conversation_id:null,expected_pointer_revision:3,observed_reply_id:null}};
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',first,vi.fn())).rejects.toThrow('lost');
  expect(storedQuestion('gm',world,{conversation:null,revision:3})).toMatchObject({request:first});
  expect(storedQuestion('gm',world,{conversation:null,revision:5})).toBeNull();
  expect(storedQuestion('gm',world,{conversation,revision:4,hasInstance:()=>false})).toBeNull();
  const hasInstance=(turn:string)=>turn===first.turn_id;
  expect(storedQuestion('gm',world,{conversation,revision:6,hasInstance})).toMatchObject({request:first});
  await expect(deliverWorldQuestion('gm',{...request,turn_id:'next',hasInstance},vi.fn())).rejects.toThrow('previous');
  expect(postWorldQuestion).toHaveBeenCalledTimes(1);
});

it.each([false,true])('refreshes once for a healthy peer without a status read (suspended %s)',async suspended=>{
  const key='dmb:world-question:v2:gm:managed:turn';
  const refresh=vi.fn(),corr=vi.fn();
  vi.useFakeTimers();
  const busy = {current:null};
  const hook=renderHook(()=>useConversationRecovery('gm',world,refresh,null,corr,undefined,
    {key:'peer running',busy}));
  await act(async()=>{});
  let release!:()=>void;
  const live=new Promise<void>(resolve=>{release=resolve;});
  vi.stubGlobal('navigator',{locks:{request:()=>live}});
  const bytes=JSON.stringify(request);
  if (!suspended) localStorage.setItem(key,bytes);
  await act(async()=>{window.dispatchEvent(new StorageEvent('storage',{key,newValue:bytes}));});
  if (!suspended) {
    await act(()=>vi.advanceTimersByTimeAsync(5000));
    expect(refresh).not.toHaveBeenCalled();
  }
  localStorage.removeItem(key);
  await act(async()=>{release();});
  await act(async()=>{window.dispatchEvent(new StorageEvent('storage',{key,oldValue:bytes}));});
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  expect(hook.result.current.blocking).toBe(false);
  hook.unmount(); vi.useRealTimers();
});

it('observes expiry after the worker renews and then disappears',async()=>{
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow();
  vi.useFakeTimers();
  const start=Date.now();
  vi.mocked(getWorldTurnOutcome).mockImplementation(async()=>({
    world_id:world,client_turn_id:request.turn_id,turn_id:id,conversation_id:conversation,graph_write:false,
    surface_id:'build',surface_instance_id:request.surface.instance_id,
    revision: Date.now()-start>=60000 ? 4 : 2, status:Date.now()-start>=180000?'expired':'running',
  }));
  const refresh=vi.fn(),corr=vi.fn();
  const hook=renderHook(()=>useConversationRecovery('gm',world,refresh,null,corr));
  try {
    await act(()=>vi.advanceTimersByTimeAsync(0));
    await act(()=>vi.advanceTimersByTimeAsync(175000));
    expect(hook.result.current.blocking).toBe(true);
    await act(()=>vi.advanceTimersByTimeAsync(21000));
    expect(hook.result.current.pending).toBeNull();
    expect(hook.result.current.blocking).toBe(false);
    expect(postWorldQuestion).toHaveBeenCalledTimes(1);
    expect(localStorage.length).toBe(0);
  } finally {hook.unmount();vi.useRealTimers();}
});


it('observes history on one clock and skips overlapping reads', async () => {
  vi.useFakeTimers();
  const refresh = vi.fn(), corr = vi.fn();
  const busy: {current:number|null} = {current:1};
  const hook = renderHook(({key}:{key:string|null}) =>
    useConversationRecovery(null,null,refresh,null,corr,undefined,{key,busy}),
    {initialProps:{key:'original'} as {key:string|null}});
  try {
    await act(()=>vi.advanceTimersByTimeAsync(750));
    expect(refresh).not.toHaveBeenCalled();
    busy.current = null;
    await act(()=>vi.advanceTimersByTimeAsync(1500));
    expect(refresh).toHaveBeenCalledTimes(1);
    hook.rerender({key:null});
    await act(()=>vi.advanceTimersByTimeAsync(60000));
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  } finally {hook.unmount(); vi.useRealTimers();}
});

it('recovers the original question after losing both stream acknowledgements',async()=>{
  vi.mocked(postWorldQuestion).mockRejectedValueOnce(new Error('old worker'));
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow();
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({
    status:'expired', world_id:world, surface_id:'build', surface_instance_id:'empty',
    turn_id:id, client_turn_id:'turn', conversation_id:conversation, revision:2, graph_write:false, continuation:true,
  });
  const failure = Object.assign(new Error('cutover'), {status:502});
  vi.mocked(continueWorldTurn).mockRejectedValueOnce(failure);
  const expired = {status:'expired', world_id:world, surface_id:'build', surface_instance_id:'empty',
    turn_id:id, client_turn_id:'turn', conversation_id:conversation, revision:2, graph_write:false, continuation:true};
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce(expired).mockResolvedValueOnce(expired);
  await expect(recoverWorldQuestion('gm',world)).rejects.toThrow('still available');
  expect(storedQuestion('gm',world)).toMatchObject({request});
  vi.mocked(continueWorldTurn).mockRejectedValueOnce(new Error('lost acknowledgement'));
  observe(request,id,'completed');
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:'found',saved_turn:{
    schema:'dmb_saved_turn_v1',world_id:world,conversation_id:conversation,turn_id:id,
    client_turn_id:'turn',client_thread_id:'thread',user_text:request.message,status:'completed',assistant_text:'Done',
    provenance:{world_id:world,surface_id:'build',surface_instance_id:'empty',primary_work:{resolution:'absent'}}}});
  expect(await recoverWorldQuestion('gm',world)).toMatchObject({status:'completed',turnId:id,answer:'Done'});
  expect(vi.mocked(continueWorldTurn).mock.calls).toEqual(Array(2).fill([request,
    {conversation_id:conversation,turn_id:id,revision:2},expect.any(AbortSignal)]));
  expect(postWorldQuestion).toHaveBeenCalledTimes(1);
  expect(localStorage.length).toBe(0);
});

import type {ActiveConversationMessages} from '../api/conversationLibraryApi';
import {recoverSavedDelivery, observeTurnDelivery, type SavedRequest} from './turnDelivery';

it.each(['build','play','plan'] as const)('continues only exact %s work and verifies the new owner',async surface=>{
  const primary_work = {kind:surface==='play'?'run':surface,object_id:'work',expected_revision:3};
  const req = {...request,primary_work,surface:{surface_id:surface,instance_id:'editor'}};
  const stored = {request:req,conversationId:conversation,storageKey:'copy',serialized:'original'} as unknown as SavedRequest;
  localStorage.setItem('copy','original');
  const row = {status:'unconfirmed',user_text:req.message,idempotency_key:'key',turn_id:id,revision:7,
    provenance:{surface_id:surface,surface_instance_id:'editor',primary_work:{...primary_work,revision:'3'}}};
  const page = {world_id:world,conversation_state:'active',conversation_id:conversation,
    active_conversation_id:conversation,messages:[row]} as unknown as ActiveConversationMessages;
  const status = {world_id:world,client_turn_id:req.turn_id,surface_id:surface,surface_instance_id:'editor',
    conversation_id:conversation,turn_id:id,revision:7,graph_write:false,status:'expired',continuation:true};
  const recover = () => recoverSavedDelivery(page,[stored],async()=> 'key',new AbortController().signal);
  row.provenance.primary_work.revision = '4';
  expect(await recover()).toBeUndefined();
  expect(getWorldTurnOutcome).not.toHaveBeenCalled();
  row.provenance.primary_work.revision = '3';
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({...status,revision:8});
  expect(await recover()).toMatchObject({sameRevision:false});
  expect(continueWorldTurn).not.toHaveBeenCalled();
  vi.mocked(continueWorldTurn).mockRejectedValueOnce(Object.assign(new Error('cutover'), {status:502}));
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce(status).mockResolvedValueOnce(status);
  await expect(recover()).rejects.toThrow('still available');
  expect(localStorage.getItem('copy')).toBe('original');
  vi.mocked(continueWorldTurn).mockClear();
  vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce(status)
    .mockResolvedValueOnce({...status,status:'completed',revision:11});
  expect(await recover()).toMatchObject({status:'completed',requestId:req.turn_id});
  expect(continueWorldTurn).toHaveBeenCalledExactlyOnceWith(req,{conversation_id:conversation,turn_id:id,revision:7},expect.any(AbortSignal));
  // Only full receipt verification may release this copy.
  expect(localStorage.getItem('copy')).toBe('original');
});

it('bounds a silent continuation and shares the wait across a page refresh',async()=>{
  vi.useFakeTimers();
  try {
    const expired = {status:'expired', world_id:world, surface_id:'build', surface_instance_id:'empty',
      turn_id:id, client_turn_id:'turn', conversation_id:conversation, revision:2, graph_write:false, continuation:true};
    vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce(expired).mockResolvedValueOnce(expired)
      .mockResolvedValue({...expired,status:'running',revision:3,continuation:false});
    vi.mocked(continueWorldTurn).mockReturnValue(new Promise(()=>{}));
    const first = new AbortController();
    const read = observeTurnDelivery(request,conversation,()=>true,first.signal);
    await vi.advanceTimersByTimeAsync(1);
    first.abort();
    const aborted = expect(read).rejects.toMatchObject({name:'AbortError'});
    const fresh = observeTurnDelivery(request,conversation,()=>true);
    await vi.advanceTimersByTimeAsync(7500);
    await aborted;
    expect(await fresh).toMatchObject({status:'running',revision:3});
    expect(continueWorldTurn).toHaveBeenCalledTimes(1);
    expect(vi.mocked(continueWorldTurn).mock.calls[0]![2].aborted).toBe(true);
  } finally {vi.useRealTimers();}
});

it.each(['build','plan'] as const)('receives a visible %s revision offer without applying a draft', async surface => {
  const req = {...request, surface:{...request.surface, surface_id:surface}, message:'The bells rang twice.'};
  const reply = await terminal(surface, req.message);
  const answer = 'Should I revise the account to say the bells rang twice?';
  reply.answer.text = answer;
  const completion = reply.plan_context.completion;
  completion.answer_segments[0].text = answer;
  const offer = {kind:'revision_offer',text:answer,author_quote:'bells rang twice',basis_quote:'once'};
  Object.assign(completion.answer_segments[0],offer);
  expect(await checkedWorldReply(req,reply)).toMatchObject({answer});
  expect((await checkedWorldReply(req,reply))?.proposal).toBeUndefined();
  for (const invalid of [{text:'Other change'}, {author_quote:'three times'}, {basis_quote:''}, {saved:true}]) {
    Object.assign(completion.answer_segments[0], offer, invalid);
    expect(await checkedWorldReply(req,reply)).toBeNull();
  }
});

it('keeps a superseded World request without blocking a newer send or leaking host predicates', async () => {
  vi.mocked(postWorldQuestion).mockRejectedValue(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',request,vi.fn())).rejects.toThrow('lost');
  const prior = storedQuestion('gm',world);
  const superseded = (id:string) => id === request.turn_id;
  await expect(deliverWorldQuestion('gm',{...request,turn_id:'next',superseded},vi.fn())).rejects.toThrow('lost');
  expect(postWorldQuestion).toHaveBeenCalledTimes(2);
  expect(vi.mocked(postWorldQuestion).mock.calls[1][0]).not.toHaveProperty('superseded');
  expect(storedQuestion('gm',world)).toEqual(prior);
  expect(localStorage.length).toBe(2);
});

it('keeps a live sender fenced on a truncated transcript until its lock releases', async () => {
  vi.stubGlobal('navigator',{locks:createTestLocks()});
  let reject!: (reason:Error)=>void;
  vi.mocked(postWorldQuestion).mockImplementationOnce(()=>new Promise((_,fail)=>{reject=fail;}))
    .mockRejectedValueOnce(new Error('second lost'));
  const first = deliverWorldQuestion('gm',request,vi.fn());
  await vi.waitFor(()=>expect(postWorldQuestion).toHaveBeenCalledOnce());
  const next = {...request,turn_id:'next',truncated:true,hasInstance:()=>false};
  await expect(deliverWorldQuestion('gm',next,vi.fn())).rejects.toThrow('previous');
  expect(postWorldQuestion).toHaveBeenCalledOnce();
  reject(new Error('first lost'));
  await expect(first).rejects.toThrow('first lost');
  await expect(deliverWorldQuestion('gm',next,vi.fn())).rejects.toThrow('second lost');
  expect(postWorldQuestion).toHaveBeenCalledTimes(2);
  expect(localStorage.length).toBe(2);
});

it('scans storage twice regardless of how many older questions are off the page', async () => {
  vi.stubGlobal('navigator', {locks:createTestLocks()});
  for (let i = 0; i < 16; i++) {
    const turn_id = 'old-' + i;
    localStorage.setItem('dmb:world-question:v2:gm:managed:' + turn_id, JSON.stringify({...request, turn_id}));
  }
  for (let i = 0; i < 48; i++) localStorage.setItem('unrelated-' + i, 'unrelated');
  const count = localStorage.length;
  const keys = vi.spyOn(Storage.prototype, 'key');
  try {
    vi.mocked(postWorldQuestion).mockRejectedValueOnce(new Error('lost stream'));
    await expect(deliverWorldQuestion('gm', {...request, truncated:true, hasInstance:()=>false}, vi.fn()))
      .rejects.toThrow('lost stream');
    expect(postWorldQuestion).toHaveBeenCalledOnce();
    expect(localStorage.length).toBe(count + 1);
    expect(keys.mock.calls.length).toBeLessThanOrEqual(2 * count);
  } finally { keys.mockRestore(); }
});

it.each(['new', 'replaced'])('checks a %s question again under the World lock after probing', async change => {
  vi.stubGlobal('navigator', {locks:createTestLocks()});
  const prefix = 'dmb:world-question:v2:gm:managed:';
  for (const turn_id of ['a', 'b']) localStorage.setItem(prefix + turn_id, JSON.stringify({...request, turn_id}));
  let first = '';
  const hasInstance = (turn:string) => {
    if (!first) first = turn;
    else {
      const turn_id = change === 'new' ? 'peer' : first;
      localStorage.setItem(prefix + turn_id, JSON.stringify({...request, turn_id, message:'Peer changed this'}));
    }
    return false;
  };
  await expect(deliverWorldQuestion('gm', {...request, truncated:true, hasInstance}, vi.fn())).rejects.toThrow('previous');
  expect(postWorldQuestion).not.toHaveBeenCalled();
});

it.each(['same','replacement','unmounted','moved'])('keeps one answer cleanup under contention as checking becomes running (%s)', async mode => {
  const locks = createTestLocks();
  vi.stubGlobal('navigator', {locks});
  const key = 'dmb:world-question:v2:gm:managed:' + id;
  const saved = {...request, turn_id:id, client_thread_id:id, surface:{...request.surface, instance_id:id}};
  const bytes = JSON.stringify(saved);
  localStorage.setItem(key, bytes);
  const page = {world_id:world, conversation_id:conversation, messages:[{
    status:'completed', assistant_text:'Saved answer', user_text:saved.message, idempotency_key:'match',
    provenance:{surface_id:'build', surface_instance_id:id, primary_work:{resolution:'absent'}},
  }]} as unknown as ActiveConversationMessages;
  let release!: () => void;
  const gate = new Promise<void>(resolve => {release = resolve;});
  const slot = pendingTurnSlotLock(world);
  const held = locks.request(slot, () => gate);
  const calls = vi.spyOn(locks, 'request');
  let running!: () => void;
  vi.mocked(getWorldTurnOutcome).mockImplementationOnce(() => new Promise(resolve => {
    running = () => resolve({world_id:world, client_turn_id:id, turn_id:conversation, conversation_id:conversation,
      surface_id:'build', surface_instance_id:id, graph_write:false, revision:1, status:'running'});
  }));
  const refresh = vi.fn(), correlation = vi.fn(async () => 'match');
  const hook = renderHook(() => useConversationRecovery('gm', world, refresh, page, correlation));
  try {
    await act(async () => {});
    expect(hook.result.current.pending).toBe('checking');
    expect(calls.mock.calls.filter(([name]) => name === slot)).toHaveLength(1);
    await act(async () => running());
    expect(hook.result.current.pending).toMatchObject({status:'pending'});
    expect(hook.result.current.blocking).toBe(true);
    expect(localStorage.getItem(key)).toBe(bytes);
    const replacement = JSON.stringify({...saved, message:'Another copy'});
    if (mode === 'replacement') localStorage.setItem(key, replacement);
    const legacy = 'dmb:world-question:v1:gm:managed';
    if (mode === 'moved') {
      localStorage.removeItem(key);
      localStorage.setItem(legacy, bytes);
    }
    if (mode === 'unmounted') hook.unmount();
    await act(async () => {release(); await held;});
    expect(localStorage.getItem(key)).toBe(mode === 'replacement' ? replacement : mode === 'unmounted' ? bytes : null);
    if (mode === 'moved') expect(localStorage.getItem(legacy)).toBe(bytes);
    if (mode !== 'unmounted') expect(hook.result.current.blocking).toBe(mode !== 'same');
    expect(calls.mock.calls.filter(([name]) => name === slot)).toHaveLength(1);
    expect(postWorldQuestion).not.toHaveBeenCalled();
  } finally {release(); hook.unmount();}
});

it('recognizes only a complete typed Graph answer on recovery',()=>{
  const baseline = request.conversation_baseline;
  const select = {question_turn:id,action:'select',key:conversation};
  expect(isConversationBaseline({...baseline,question_answer:select})).toBe(true);
  for (const answer of [{...select,key:'not an id'}, {...select,action:'text'},
    {question_turn:id,action:['cancel']}, {question_turn:id,action:'select'}]) {
    expect(isConversationBaseline({...baseline,question_answer:answer})).toBe(false);
  }
  expect(isConversationBaseline({...baseline,observed_reply_id:null,question_answer:select})).toBe(false);
});

it.each(['question_answer_stale','conversation_changed','offline'])('retires only a proven stale Graph answer (%s)',async code=>{
  const baseline={...request.conversation_baseline,question_answer:{action:'select' as const,question_turn:id,key:conversation}};
  const req={...request,conversation_baseline:baseline};
  const error=code==='offline' ? new Error(code) : new LiveApiError(code,409,{code});
  vi.mocked(postWorldQuestion).mockRejectedValueOnce(error);
  await expect(deliverWorldQuestion('gm',req,vi.fn())).rejects.toBe(error);
  if(code==='question_answer_stale') expect(storedQuestion('gm',world)).toBeNull();
  else expect(storedQuestion('gm',world)).toMatchObject({request:{conversation_baseline:baseline}});
});

it('does not restore an interrupted choice as an unbound composer draft',async()=>{
  const choice={...request,conversation_baseline:{...request.conversation_baseline,
    question_answer:{action:'select' as const,question_turn:id,key:conversation}}};
  vi.mocked(postWorldQuestion).mockRejectedValueOnce(new Error('lost stream'));
  await expect(deliverWorldQuestion('gm',choice,vi.fn())).rejects.toThrow('lost');
  observe(choice,id,'abandoned');
  const scope={conversation,revision:3};
  const refresh=vi.fn(), corr=vi.fn();
  const hook=renderHook(()=>useConversationRecovery('gm',world,refresh,null,corr,scope));
  await act(async()=>{});
  expect(hook.result.current.pending).toMatchObject({status:'failed',request:choice});
  expect(hook.result.current.interruptedDraft).toBeNull();
  expect(hook.result.current.blocking).toBe(false);
  hook.unmount();
});

it('recovers a capability question without an operation and rejects a fabricated receipt', async () => {
  const command = {...request,turn_id:id,client_thread_id:id,surface:{...request.surface,instance_id:id}};
  vi.mocked(postWorldQuestion).mockRejectedValueOnce(new Error('offline'));
  await expect(deliverWorldQuestion('gm',command,vi.fn())).rejects.toThrow('offline');
  const saved = {schema:'dmb_saved_turn_v1',world_id:world,conversation_id:conversation,turn_id:conversation,
    client_turn_id:id,user_text:command.message,status:'completed',assistant_text:'Which Shepherd?',
    provenance:{world_id:world,surface_id:'build',surface_instance_id:id,primary_work:{resolution:'absent'},capability_reply:true}};
  for (const change of [{provenance:{...saved.provenance,graph_write_root_turn_id:conversation}},
      {graph_write_receipt:{node_id:'witness',assertion_id:'edge'}}]) {
    observe(command,conversation,'completed',false);
    vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'found',saved_turn:{...saved,...change}});
    await expect(recoverWorldQuestion('gm',world)).rejects.toThrow('Graph operation');
  }
  observe(command,conversation,'completed',false);
  vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:'found',saved_turn:saved});
  expect(await recoverWorldQuestion('gm',world)).toMatchObject({status:'completed',answer:'Which Shepherd?'});
  expect(postWorldQuestion).toHaveBeenCalledTimes(1);
});
