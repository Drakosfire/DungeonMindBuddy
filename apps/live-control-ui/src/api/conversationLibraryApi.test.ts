import {beforeEach,expect,it,vi} from 'vitest';
import {readConversationTurns,readExportTurns,verifyExportTurns,resumeConversation,changeConversationLifecycle,readConversationMessages,readActiveConversationMessages,validateMessageLinks} from './conversationLibraryApi';
import {authenticatedApiFetch} from './liveApi';
import type {BrowserHistoryStep, ObserveHistoryStep} from '../agentInteraction/browserReplyTiming';
vi.mock('./liveApi',async original=>({...await original<typeof import('./liveApi')>(),authenticatedApiFetch:vi.fn()}));
const cid='11111111-1111-4111-8111-111111111111',tid='22222222-2222-4222-8222-222222222222';
const source={world_id:'world',conversation_id:cid,turn_id:tid,document_id:'page',surface_id:'build'};
const object={kind:'questions',questions:[{text:'Which shop?'}],source};
const page=()=>({schema:'dmb_conversation_library_turns_v3',world_id:'world',conversation_id:cid,turns:[{turn_id:tid,sequence:1,status:'completed',user_text:'Ask me',assistant_text:'',retry_context:null,reply_object:object}],next_before_sequence:null});
function response(body:unknown,headers?:HeadersInit){vi.mocked(authenticatedApiFetch).mockResolvedValue({response:Response.json(body,{headers})} as Awaited<ReturnType<typeof authenticatedApiFetch>>);}
beforeEach(()=>vi.clearAllMocks());
it.each([502,504,403])('preserves HTTP %i for non-JSON deletion errors',async status=>{
 vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({response:new Response('<html>',{status})} as Awaited<ReturnType<typeof authenticatedApiFetch>>);
 await expect(changeConversationLifecycle({world_id:'world',conversation_id:cid,command_id:tid,expected_pointer_revision:8,expected_active_conversation_id:cid},'delete')).rejects.toMatchObject({status});
});
it.each([true, false])('joins the active message request, JSON and validation once with valid owner=%s', async valid => {
 const steps: string[] = [];
 const requestIds: string[] = [];
 const requestId = 'a'.repeat(32);
 const observe: ObserveHistoryStep = (name: BrowserHistoryStep) => {
  steps.push(`start ${name}`);
  return id => { steps.push(`end ${name}`); if (id) requestIds.push(id); };
 };
 response({schema:'dmb_active_conversation_messages_v5',world_id:valid?'world':'other',
  conversation_state:'absent',conversation_id:null,active_conversation_id:null,pointer_revision:0,
  messages:[],next_before_sequence:null},{'x-buddy-history-request':requestId});
 const read = readActiveConversationMessages('world', undefined, undefined, observe);
 if (valid) await expect(read).resolves.toMatchObject({conversation_state:'absent'});
 else await expect(read).rejects.toThrow('different owner');
 expect(authenticatedApiFetch).toHaveBeenCalledTimes(1);
 expect(requestIds).toEqual([requestId]);
 expect(steps).toEqual(['start active-message-request','end active-message-request','start active-message-json',
  'end active-message-json','start active-message-validation','end active-message-validation']);
});
it('negotiates the saved selection through Accept', async () => {
 const passage={title:'The watch',text:'  It dims.\nThen blue light.  '};
 const saved=page();
 response({...saved,turns:[{...saved.turns[0],selected_passage:passage}]});
 expect((await readConversationTurns('world',cid)).turns[0].selected_passage).toEqual(passage);
 const formats=new Headers(vi.mocked(authenticatedApiFetch).mock.calls.at(-1)?.[1]?.headers);
 expect(formats.get('accept')?.split(',')).toContain('application/vnd.buddy.selected-passage-v1+json');
});
it('admits exact read-only object scope and preserves empty prose',async()=>{response(page());expect((await readConversationTurns('world',cid)).turns[0].assistant_text).toBe('');});
it.each(['world_id','conversation_id','turn_id','surface_id','document_id'])('refuses a foreign or missing object %s',async field=>{const value=page();value.turns[0].reply_object={...object,source:{...source,[field]:field==='document_id'?'':'foreign'}};response(value);await expect(readConversationTurns('world',cid)).rejects.toThrow();});
it.each([
 {kind:'questions',questions:[],source},
 {kind:'questions',questions:[{text:' '}],source},
 {...object,execute:true},
 {kind:'questions',questions:[{text:'Question',answer:'invented'}],source},
 {kind:'page_object',object_kind:'execute',source},
 {kind:'build_graph_reference',placement_sha256:'not-a-digest',source},
 {kind:'build_graph_reference',placement_sha256:'a'.repeat(64),source:{...source,surface_id:'plan'}},
])('refuses malformed typed objects',async object=>{const value=page();response({...value,turns:[{...value.turns[0],retry_context:null,reply_object:object}]});await expect(readConversationTurns('world',cid)).rejects.toThrow();});
it('refuses objects on incomplete turns and an obsolete projection schema',async()=>{const value=page();response({...value,turns:[{...value.turns[0],status:'running'}]});await expect(readConversationTurns('world',cid)).rejects.toThrow();response({...value,schema:'dmb_conversation_library_turns_v1'});await expect(readConversationTurns('world',cid)).rejects.toThrow();});
it('admits page labels without making their review executable',async()=>{const value=page();response({...value,turns:[{...value.turns[0],reply_object:{kind:'page_object',object_kind:'plan',source}}]});expect((await readConversationTurns('world',cid)).turns[0].reply_object?.kind).toBe('page_object');});
it('admits a Build Graph placement digest as a saved reply descriptor',async()=>{const value=page();
 const review={kind:'build_graph_reference',placement_sha256:'a'.repeat(64),source};
 response({...value,turns:[{...value.turns[0],reply_object:review}]});
 expect((await readConversationTurns('world',cid)).turns[0].reply_object).toEqual(review);
});

it('retains captured reference input and rejects a foreign World',async()=>{
 const references={schema:'dmb_authored_references_v2',references:[{schema:'dmb_authored_graph_reference_v1',managed_world_id:'world',native_world_id:'native',binding_version:1,graph_revision:'revision',node_id:'node',label:'Selected object'}]};
 const value=page();response({...value,turns:[{...value.turns[0],authored_references:references}]});
 expect((await readConversationTurns('world',cid)).turns[0].authored_references).toEqual(references);
 references.references[0].managed_world_id='foreign';response({...value,turns:[{...value.turns[0],authored_references:references}]});
 await expect(readConversationTurns('world',cid)).rejects.toThrow('reference input');
});

it('accepts only the exact durable reopen receipt',async()=>{
 const command={world_id:'world',conversation_id:cid,command_id:tid,expected_pointer_revision:4,expected_active_conversation_id:null};
 const receipt={world_id:'world',conversation_id:cid,command_id:tid,command_kind:'reopen',active_conversation_id:cid,pointer_revision:5,recorded_at:'2026-11-05T12:00:00Z'};
 response(receipt);expect(await resumeConversation(command)).toEqual(receipt);
 for(const patch of [{command_kind:'new'},{world_id:'foreign'},{active_conversation_id:null},{pointer_revision:6},{command_id:cid},{conversation_id:tid}]){response({...receipt,...patch});await expect(resumeConversation(command)).rejects.toThrow(/switch/);}
});

it('validates lifecycle receipt operation and exact resulting active pointer',async()=>{
 const command={world_id:'world',conversation_id:cid,command_id:tid,expected_pointer_revision:4,expected_active_conversation_id:cid};
 const receipt={world_id:'world',conversation_id:cid,command_id:tid,command_kind:'trash',active_conversation_id:null,pointer_revision:5,recorded_at:'2026-11-05T12:00:00Z'};
 response(receipt);expect(await changeConversationLifecycle(command,'trash')).toEqual(receipt);
 for(const patch of [{command_kind:'restore'},{active_conversation_id:cid},{world_id:'foreign'},{pointer_revision:6}]){response({...receipt,...patch});await expect(changeConversationLifecycle(command,'trash')).rejects.toThrow('lifecycle');}
 response({...receipt,command_kind:'restore'});expect((await changeConversationLifecycle({...command,expected_active_conversation_id:null},'restore')).active_conversation_id).toBeNull();
});

it('validates that permanent deletion preserves the current conversation pointer',async()=>{
 const command={world_id:'world',conversation_id:cid,command_id:tid,expected_pointer_revision:4,expected_active_conversation_id:tid};
 const receipt={world_id:'world',conversation_id:cid,command_id:tid,command_kind:'delete',active_conversation_id:tid,pointer_revision:5,recorded_at:'2026-11-05T12:00:00Z'};
 response(receipt);expect(await changeConversationLifecycle(command,'delete')).toEqual(receipt);
 response({...receipt,active_conversation_id:null});await expect(changeConversationLifecycle(command,'delete')).rejects.toThrow('lifecycle');
 const activeCommand={...command,expected_active_conversation_id:cid};
 response({...receipt,active_conversation_id:null});
 expect((await changeConversationLifecycle(activeCommand,'delete')).active_conversation_id).toBeNull();
 response({...receipt,active_conversation_id:cid});
 await expect(changeConversationLifecycle(activeCommand,'delete')).rejects.toThrow('lifecycle');
});

it('accepts exact saved-message previews but never full-detail metadata in that contract',async()=>{
 const preview={schema:'dmb_conversation_messages_v1',world_id:'world',conversation_id:cid,messages:[{turn_id:tid,sequence:2,status:'completed',user_text:'Original question',assistant_text:'Saved answer'}],next_before_sequence:2};
 response(preview);expect((await readConversationMessages('world',cid)).messages[0].assistant_text).toBe('Saved answer');
 for(const patch of [{world_id:'foreign'},{conversation_id:tid},{next_before_sequence:3},{messages:[{...preview.messages[0],reply_object:null}]},{messages:[{...preview.messages[0],sequence:0}]}]){response({...preview,...patch});await expect(readConversationMessages('world',cid)).rejects.toThrow();}
 response(preview);await expect(readConversationMessages('world',cid,2)).rejects.toThrow();
});


it('admits only scoped active-message metadata without execution or action grants',async()=>{
 const v={schema:'dmb_active_conversation_messages_v4',world_id:'world',conversation_state:'active',conversation_id:cid,active_conversation_id:cid,pointer_revision:4,
  messages:[{turn_id:tid,idempotency_key:tid,revision:2,sequence:3,status:'completed',user_text:'Question',assistant_text:'Answer',citation_preview:null,reply_object:null,authored_references:null,provenance:{world_id:'world',surface_id:'build'}}],next_before_sequence:3};
 response(v);expect((await readActiveConversationMessages('world')).messages[0].assistant_text).toBe('Answer');
 const pending={...v.messages[0],plan_suggestion_id:tid,provenance:{world_id:'world',surface_id:'plan',
   primary_work:{kind:'plan',resolution:'resolved',object_id:cid,object_revision:3}}};
 const v5={...v,schema:'dmb_active_conversation_messages_v5'};
 response({...v5,messages:[pending]});
 expect((await readActiveConversationMessages('world')).messages[0].plan_suggestion_id).toBe(tid);
 for(const patch of [{plan_review_state:'discarded'},{plan_suggestion_id:'bad'},{status:'failed'},
   {provenance:{...pending.provenance,surface_id:'play'}},{provenance:{...pending.provenance,primary_work:{resolution:'absent'}}}]) {
   response({...v5,messages:[{...pending,...patch}]});
   await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
 const shared={...pending,provenance:{...pending.provenance,primary_work:{kind:null,resolution:"absent"}},
   plan_suggestion_basis:{world_id:"world",document_id:cid,work_revision_id:tid,object_revision:3,revision_n:2,content_sha256:"f".repeat(64)}};
 response({...v5,messages:[shared]});
 expect((await readActiveConversationMessages('world')).messages[0].plan_suggestion_basis).toEqual(shared.plan_suggestion_basis);
 for(const change of [{world_id:"foreign"},{object_revision:0},{work_revision_id:"bad"},{editor_json:"private"}]){
   response({...v5,messages:[{...shared,plan_suggestion_basis:{...shared.plan_suggestion_basis,...change}}]});
   await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
 const plan = {...v.messages[0], provenance:{world_id:'world',surface_id:'plan'}, plan_review_state:'discarded'};
 response({...v,messages:[plan]});
 expect((await readActiveConversationMessages('world')).messages[0].plan_review_state).toBe('discarded');
 for (const row of [{...plan, status:'running'}, {...plan, plan_review_state:'editing'}, {...plan, provenance:v.messages[0].provenance}]) {
   response({...v,messages:[row]});
   await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
 for(const patch of [{world_id:'foreign'},{active_conversation_id:tid},{pointer_revision:-1},{next_before_sequence:4},{messages:[{...v.messages[0],completion:{}}]},{messages:[{...v.messages[0],provenance:{world_id:'foreign'}}]}]){response({...v,...patch});await expect(readActiveConversationMessages('world')).rejects.toThrow();}
 response(v);await expect(readActiveConversationMessages('world',3)).rejects.toThrow();
 response({...v,conversation_state:'absent',conversation_id:null,active_conversation_id:null,messages:[],next_before_sequence:null});expect((await readActiveConversationMessages('world')).conversation_state).toBe('absent');
});

it('reads saved passage links as metadata on completed turns', async () => {
  const receipt = { turn_id: tid, document_id: cid, title: 'My page' };
  const message = {
    turn_id: tid, idempotency_key: tid, revision: 2, sequence: 3, status: 'completed',
    user_text: 'Do it.', assistant_text: 'Saved the revised passage.',
    citation_preview: null, reply_object: null, authored_references: null,
    provenance: { world_id: 'world', surface_id: 'build' }, saved_passage: receipt,
  };
  const page = {
    schema: 'dmb_active_conversation_messages_v4', world_id: 'world', conversation_state: 'active',
    conversation_id: cid, active_conversation_id: cid, pointer_revision: 4,
    messages: [message], next_before_sequence: null,
  };
  response(page);
  expect((await readActiveConversationMessages('world')).messages[0]?.saved_passage).toEqual(receipt);
  const saved_passage = { ...receipt, change: { before: 'Old', after: 'New' } };
  const owner = { ...message, provenance: { ...message.provenance, capability_reply: true }, saved_passage };
  response({ ...page, messages: [owner] });
  expect((await readActiveConversationMessages('world')).messages[0]?.saved_passage).toEqual(saved_passage);
  for (const patch of [
    { provenance: message.provenance },
    { saved_passage: { ...saved_passage, turn_id: cid } },
    { graph_write_receipt: {} }, { user_question: {} },
    { provenance: { ...owner.provenance, graph_write_root_turn_id: tid } },
  ]) {
    response({ ...page, messages: [{ ...owner, ...patch }] });
    await expect(readActiveConversationMessages('world')).rejects.toThrow('Saved passage');
  }
  for (const change of [
    { status: 'running' },
    { saved_passage: { ...receipt, turn_id: 'invalid' } },
    { saved_passage: { ...receipt, document_id: 'invalid' } },
    { saved_passage: { ...receipt, href: '/graph?world=foreign' } },
  ]) {
    response({ ...page, messages: [{ ...message, ...change }] });
    await expect(readActiveConversationMessages('world')).rejects.toThrow('Saved passage');
  }
});

it('reads saved Graph receipt IDs as metadata on completed turns', async () => {
  const receipt = { node_id: 'entity:saved', assertion_id: 'assertion:saved' };
  const message = {
    turn_id: tid, idempotency_key: tid, revision: 2, sequence: 3, status: 'completed',
    user_text: 'Create and connect', assistant_text: 'Saved both records.',
    citation_preview: null, reply_object: null, authored_references: null,
    provenance: { world_id: 'world', surface_id: 'build' }, graph_write_receipt: receipt,
  };
  const page = {
    schema: 'dmb_active_conversation_messages_v4', world_id: 'world', conversation_state: 'active',
    conversation_id: cid, active_conversation_id: cid, pointer_revision: 4,
    messages: [message], next_before_sequence: null,
  };
  response(page);
  expect((await readActiveConversationMessages('world')).messages[0]?.graph_write_receipt).toEqual(receipt);
  const pair = { ...receipt, additional_assertion_id: 'assertion:second' };
  response({ ...page, messages: [{ ...message, graph_write_receipt: pair }] });
  expect((await readActiveConversationMessages('world')).messages[0]?.graph_write_receipt).toEqual(pair);
  const standalone = { ...receipt, assertion_id: null };
  response({ ...page, messages: [{ ...message, graph_write_receipt: standalone }] });
  expect((await readActiveConversationMessages('world')).messages[0]?.graph_write_receipt).toEqual(standalone);
  for (const change of [
    { status: 'running' },
    { provenance: { ...message.provenance, capability_reply: true } },
    { graph_write_receipt: { ...receipt, change: { before: null } } },
    { graph_write_receipt: { ...standalone, change: { before: null, after: 'Invented' } } },
    { graph_write_receipt: { ...receipt, change: { before: null, after: 'Fact', href: '/foreign' } } },
    { graph_write_receipt: { node_id: receipt.node_id } },
    { graph_write_receipt: { ...pair, assertion_id: null } },
    { graph_write_receipt: { ...pair, additional_assertion_id: receipt.assertion_id } },
    { graph_write_receipt: { ...pair, additional_assertion_id: null } },
    { graph_write_receipt: { ...receipt, assertion_id: '' } },
    { graph_write_receipt: { ...receipt, href: '/graph?world=foreign' } },
  ]) {
    response({ ...page, messages: [{ ...message, ...change }] });
    await expect(readActiveConversationMessages('world')).rejects.toThrow('Graph write receipt');
  }
});

it('validates saved statblock links as scoped display metadata',async()=>{
 const reference={name:'Meat Mind',world_id:'world',draft_id:'33333333-3333-4333-8333-333333333333',revision_id:'rev_dda9582a88ad4724997306791736975b'};
 const v={schema:'dmb_active_conversation_messages_v4',world_id:'world',conversation_state:'active',conversation_id:cid,active_conversation_id:cid,pointer_revision:4,
  messages:[{turn_id:tid,idempotency_key:tid,revision:2,sequence:3,status:'completed',user_text:'Find the Meat Mind statblock',assistant_text:'Found it',citation_preview:null,reply_object:null,authored_references:null,provenance:{world_id:'world',surface_id:'plan'},saved_statblocks:[reference]}],next_before_sequence:null};
 response(v);expect((await readActiveConversationMessages('world')).messages[0]?.saved_statblocks).toEqual([reference]);
 for(const bad of [{...reference,world_id:'foreign'},{...reference,draft_id:'not-a-uuid'},{...reference,revision_id:'latest'},{...reference,extra:true}]){
  response({...v,messages:[{...v.messages[0],saved_statblocks:[bad]}]});await expect(readActiveConversationMessages('world')).rejects.toThrow('invalid');
 }
});

it('loads saved selections in the lightweight contract and rejects foreign or forged input',async()=>{
 const ref={schema:'dmb_authored_graph_reference_v1',managed_world_id:'world',native_world_id:'native',binding_version:1,graph_revision:'pinned',node_id:'node',label:'Selected object'};
 const bundle={schema:'dmb_authored_references_v2',references:[ref]};
 const v={schema:'dmb_active_conversation_messages_v4',world_id:'world',conversation_state:'active',conversation_id:cid,active_conversation_id:cid,pointer_revision:4,
  messages:[{turn_id:tid,idempotency_key:tid,revision:2,sequence:3,status:'interrupted',user_text:'Question',assistant_text:null,citation_preview:null,reply_object:null,authored_references:bundle,provenance:{world_id:'world',surface_id:'plan'}}],next_before_sequence:null};
 response(v);expect((await readActiveConversationMessages('world')).messages[0].authored_references).toEqual(bundle);
 for(const refs of [{...bundle,references:[{...ref,managed_world_id:'foreign'}]},{...bundle,authority:'granted'},{...bundle,schema:'unknown'}]){
  response({...v,messages:[{...v.messages[0],authored_references:refs}]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
 const {authored_references:_,...missing}=v.messages[0];response({...v,messages:[missing]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
});


it('admits a scoped Plan connected-page descriptor but rejects other surfaces or missing v4 fields',async()=>{
 const provenance={world_id:'world',surface_id:'plan',primary_work:{object_id:'saved-plan'}};
 const object={kind:'page_object',object_kind:'connected_page',source:{world_id:'world',conversation_id:cid,turn_id:tid,document_id:'saved-plan',surface_id:'plan'}};
 const row={turn_id:tid,idempotency_key:tid,revision:2,sequence:3,status:'completed',user_text:'Create a page',assistant_text:'Preview ready',citation_preview:null,authored_references:null,reply_object:object,provenance};
 const page={schema:'dmb_active_conversation_messages_v4',world_id:'world',conversation_state:'active',conversation_id:cid,active_conversation_id:cid,pointer_revision:4,messages:[row],next_before_sequence:null};
 response(page);expect((await readActiveConversationMessages('world')).messages[0].reply_object).toEqual(object);
 for(const bad of [{...object,object_kind:'relationship'},{...object,source:{...object.source,world_id:'foreign'}},{...object,source:{...object.source,document_id:'another-plan'}},{...object,source:{...object.source,turn_id:cid}}]){
  response({...page,messages:[{...row,reply_object:bad}]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
 const {reply_object:_,...old}=row;response({...page,messages:[old]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
 response({...page,schema:'dmb_active_conversation_messages_v3'});await expect(readActiveConversationMessages('world')).rejects.toThrow();
});

it('requires the transcript cursor to advance to the first turn of a nonempty page', async () => {
 const value = page();
 response({...value, next_before_sequence: 1});
 expect((await readConversationTurns('world', cid, 2)).next_before_sequence).toBe(1);
 response({...value, next_before_sequence: 2});
 await expect(readConversationTurns('world', cid, 2)).rejects.toThrow('Transcript cursor');
 response({...value, turns: [], next_before_sequence: 2});
 await expect(readConversationTurns('world', cid, 2)).rejects.toThrow('Transcript cursor');
 response({...value, turns: []});
 expect((await readConversationTurns('world', cid, 2)).turns).toEqual([]);
});

it.each([422, 403])('negotiates legacy export only for the selector rejection (status %i)', async status => {
 const fetch = vi.mocked(authenticatedApiFetch);
 response(page());
 fetch.mockResolvedValueOnce({
  response: Response.json({detail: 'Unexpected or repeated conversation selector'}, {status}),
 } as Awaited<ReturnType<typeof authenticatedApiFetch>>);
 const result = readExportTurns('world', cid);
 if (status === 422) {
  await expect(result).resolves.toEqual({...page(), page_sha256: null});
  expect(fetch.mock.calls.map(([url]) => new URLSearchParams(String(url).split('?')[1]).get('view')))
   .toEqual(['full', null]);
 } else {
  await expect(result).rejects.toMatchObject({status});
  expect(fetch).toHaveBeenCalledTimes(1);
 }
});

it('binds a Build suggestion to a completed Build page in shared history',async()=>{
 const work={resolution:'resolved',kind:'build',object_id:'gate'};
 const row={turn_id:tid,idempotency_key:tid,revision:3,sequence:1,status:'completed',user_text:'Write',
   assistant_text:'Ready',citation_preview:null,reply_object:null,authored_references:null,
   provenance:{world_id:'world',surface_id:'build',surface_resolution:'resolved',primary_work:work},build_suggestion_id:tid};
 const v={schema:'dmb_active_conversation_messages_v5',world_id:'world',conversation_state:'active',
   conversation_id:cid,active_conversation_id:cid,pointer_revision:1,messages:[row],next_before_sequence:null};
 response(v);
 expect((await readActiveConversationMessages('world')).messages[0].build_suggestion_id).toBe(tid);
 for (const patch of [{status:'failed'},{build_suggestion_id:'bad'},{provenance:{...row.provenance,surface_id:'plan'}},
     {provenance:{...row.provenance,primary_work:{...work,object_id:null}}}]) {
   response({...v,messages:[{...row,...patch}]});
   await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
});

it('keeps answers readable when a World Build review link cannot be verified',async()=>{
 const basis={kind:'build',object_id:'gate',expected_revision:3,expected_content_sha256:'a'.repeat(64)};
 const row={turn_id:cid,idempotency_key:tid,revision:3,sequence:1,status:'completed',user_text:'Write',
   assistant_text:'Ready',citation_preview:null,reply_object:null,authored_references:null,
   provenance:{world_id:'world',surface_id:'build',surface_resolution:'resolved',primary_work:{resolution:'absent'}},
   build_suggestion_id:tid,build_suggestion_basis:basis};
 const v={schema:'dmb_active_conversation_messages_v5',world_id:'world',conversation_state:'active',
   conversation_id:cid,active_conversation_id:cid,pointer_revision:1,messages:[row],next_before_sequence:null};
 response(v);
 expect((await readActiveConversationMessages('world')).messages[0].build_suggestion_basis).toEqual(basis);
 const {build_suggestion_basis:_,...incomplete}=row;
 response({...v,messages:[incomplete]});
 const [answer]=(await readActiveConversationMessages('world')).messages;
 expect(answer.assistant_text).toBe('Ready');
 expect(answer.build_suggestion_id).toBeUndefined();
 for(const patch of [{build_suggestion_id:cid},{build_suggestion_basis:{...basis,expected_revision:0}},
   {build_suggestion_basis:{...basis,unexpected:true}},{provenance:{...row.provenance,surface_id:'plan'}}]){
   response({...v,messages:[{...row,...patch}]});
   const [delivered]=(await readActiveConversationMessages('world')).messages;
   expect(delivered.assistant_text).toBe('Ready');
   expect(delivered.build_suggestion_id).toBeUndefined();
   expect(delivered.build_suggestion_basis).toBeUndefined();
 }
});

it('accepts bounded draft counts only on completed World replies', async()=>{
 const row={turn_id:tid,idempotency_key:tid,revision:3,sequence:1,status:'completed',user_text:'Write',
   assistant_text:'One and two',citation_preview:null,reply_object:null,authored_references:null,
   provenance:{world_id:'world',surface_id:'plan',primary_work:{resolution:'absent'}},conversation_draft_count:2};
 const v={schema:'dmb_active_conversation_messages_v5',world_id:'world',conversation_state:'active',
   conversation_id:cid,active_conversation_id:cid,pointer_revision:1,messages:[row],next_before_sequence:null};
 response(v);
 expect((await readActiveConversationMessages('world')).messages[0].conversation_draft_count).toBe(2);
 for (const patch of [{status:'failed'},{conversation_draft_count:129},{conversation_draft_count:0},
     {conversation_draft_count:1.5},{conversation_draft_available:true},
     {provenance:{...row.provenance,primary_work:{resolution:'resolved'}}}]) {
   response({...v,messages:[{...row,...patch}]});
   await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
});

it('accepts only bounded display lineage in the versioned active-message projection',async()=>{
 const next='33333333-3333-4333-8333-333333333333';
 const lineage={root_id:tid,predecessor_id:null,successor_id:next,ordinal:0};
 const row={turn_id:tid,idempotency_key:tid,revision:2,sequence:1,status:'interrupted',user_text:'Question',assistant_text:null,citation_preview:null,reply_object:null,authored_references:null,provenance:{world_id:'world',surface_id:'build',primary_work:{kind:'build'}},retry_lineage:lineage};
 const v={schema:'dmb_active_conversation_messages_v5',world_id:'world',conversation_state:'active',conversation_id:cid,active_conversation_id:cid,pointer_revision:1,messages:[row],next_before_sequence:null};
 response(v);expect((await readActiveConversationMessages('world')).messages[0].retry_lineage).toEqual(lineage);
 for(const surface_id of ['workspace','build','play','plan']){
  const provenance={world_id:'world',surface_id,surface_instance_id:'origin',primary_work:{resolution:'absent',kind:null}};
  response({...v,messages:[{...row,provenance}]});
  expect((await readActiveConversationMessages('world')).messages[0].retry_lineage).toEqual(lineage);
  for(const denied of [{surface_id:'unknown'},{surface_instance_id:''},{capability_reply:true},{direct_graph_write:true}]){
   response({...v,messages:[{...row,provenance:{...provenance,...denied}}]});
   await expect(readActiveConversationMessages('world')).rejects.toThrow();
  }
 }
 for(const bad of [{...lineage,eligible:true},{...lineage,root_id:next},{...lineage,successor_id:tid},{...lineage,ordinal:-1},{...lineage,successor_id:null}]){
  response({...v,messages:[{...row,retry_lineage:bad}]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
 }
 response({...v,schema:'dmb_active_conversation_messages_v4'});await expect(readActiveConversationMessages('world')).rejects.toThrow();
 response({...v,messages:[{...row,provenance:{...row.provenance,world_id:'foreign'}}]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
 const child={...row,turn_id:next,idempotency_key:next,sequence:2,retry_lineage:{root_id:tid,predecessor_id:tid,successor_id:null,ordinal:1}};
 const origin={world_id:'world',surface_id:'build',surface_instance_id:'original',primary_work:{resolution:'absent',kind:null}};
 const parent={...row,provenance:origin};
 response({...v,messages:[parent,{...child,provenance:origin}]});
 expect((await readActiveConversationMessages('world')).messages).toHaveLength(2);
 for(const provenance of [child.provenance,{...origin,surface_id:'plan'},{...origin,surface_instance_id:'other'}]){
  const other={...child,provenance};
  response({...v,messages:[parent,other]});
  await expect(readActiveConversationMessages('world')).rejects.toThrow('retry origin');
  response({...v,messages:[other],next_before_sequence:2});
  const newest=await readActiveConversationMessages('world');
  response({...v,messages:[parent]});
  const earlier=await readActiveConversationMessages('world',2);
  expect(()=>validateMessageLinks([...earlier.messages,...newest.messages])).toThrow('retry origin');
 }
 response({...v,messages:[row,child]});expect((await readActiveConversationMessages('world')).messages).toHaveLength(2);
 response({...v,messages:[{...row,retry_lineage:{...lineage,successor_id:'44444444-4444-4444-8444-444444444444'}},child]});await expect(readActiveConversationMessages('world')).rejects.toThrow('predecessor');
 response({...v,messages:[row,{...child,retry_lineage:{...child.retry_lineage,root_id:next}}]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
 response({...v,messages:[row,{...child,turn_id:tid}]});await expect(readActiveConversationMessages('world')).rejects.toThrow();
});

it('opens the v4 transcript after the exact unsupported-selector response on rollback',async()=>{
 const v={schema:'dmb_active_conversation_messages_v4',world_id:'world',conversation_state:'active',conversation_id:cid,active_conversation_id:cid,pointer_revision:4,
  messages:[{turn_id:tid,idempotency_key:tid,revision:2,sequence:3,status:'completed',user_text:'Question',assistant_text:'Answer',citation_preview:null,reply_object:null,authored_references:null,provenance:{world_id:'world',surface_id:'build'}}],next_before_sequence:null};
 const fetch=vi.mocked(authenticatedApiFetch),signal=new AbortController().signal;
 fetch.mockResolvedValueOnce({response:Response.json({detail:'Unexpected or repeated conversation selector'},{status:422})} as Awaited<ReturnType<typeof authenticatedApiFetch>>)
  .mockResolvedValueOnce({response:Response.json(v)} as Awaited<ReturnType<typeof authenticatedApiFetch>>);
 expect((await readActiveConversationMessages('world',9,signal)).messages[0].assistant_text).toBe('Answer');
 expect(fetch).toHaveBeenCalledTimes(2);
 expect(String(fetch.mock.calls[0][0])).toContain('retry_lineage=true');
 expect(String(fetch.mock.calls[1][0])).not.toContain('retry_lineage');
 expect(String(fetch.mock.calls[1][0])).toContain('before_sequence=9');
 expect(fetch.mock.calls[1][1]?.signal).toBe(signal);
});
it.each([[403,'Forbidden'],[422,'Different invalid selector']] as const)('does not fall back on unrelated error %s',async(status,detail)=>{
 vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({response:Response.json({detail},{status})} as Awaited<ReturnType<typeof authenticatedApiFetch>>);
 await expect(readActiveConversationMessages('world')).rejects.toThrow();
 expect(authenticatedApiFetch).toHaveBeenCalledTimes(1);
});
it('does not fall back when the request was aborted',async()=>{
 const controller=new AbortController();controller.abort();
 vi.mocked(authenticatedApiFetch).mockRejectedValueOnce(new DOMException('Aborted','AbortError'));
 await expect(readActiveConversationMessages('world',undefined,controller.signal)).rejects.toThrow();
 expect(authenticatedApiFetch).toHaveBeenCalledTimes(1);
});
it('does not retry an unsupported selector after cancellation',async()=>{
 const controller=new AbortController();controller.abort();
 vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({response:Response.json({detail:'Unexpected or repeated conversation selector'},{status:422})} as Awaited<ReturnType<typeof authenticatedApiFetch>>);
 await expect(readActiveConversationMessages('world',undefined,controller.signal)).rejects.toThrow();
 expect(authenticatedApiFetch).toHaveBeenCalledTimes(1);
});

it('requests and verifies 100 turns only for export, keeping normal history bounded', async () => {
 const turns = Array.from({length: 100}, (_, i) => ({
  ...page().turns[0], sequence: i + 1, reply_object: null,
  turn_id: tid.slice(0, -3) + String(i).padStart(3, '0'),
 }));
 const digest = {page_sha256: 'a'.repeat(64), next_before_sequence: 1};
 response({...page(), turns, ...digest});
 expect((await readExportTurns('world', cid, 101)).turns).toHaveLength(100);
 response({schema:'dmb_conversation_library_turn_digest_v1', world_id:'world', conversation_id:cid, ...digest});
 await verifyExportTurns('world', cid, digest, 101);
 expect(vi.mocked(authenticatedApiFetch).mock.calls.map(([url]) =>
  Object.fromEntries(new URLSearchParams(String(url).split('?')[1]))
 )).toEqual(['full', 'digest'].map(view => ({limit: '100', view, before_sequence: '101'})));
 response({...page(), turns: [...turns, {...turns[0], sequence: 101}], ...digest});
 await expect(readExportTurns('world', cid)).rejects.toThrow('Transcript differs');
 response({...page(), turns: turns.slice(0, 51)});
 await expect(readConversationTurns('world', cid)).rejects.toThrow('Transcript differs');
});

it('accepts only distinct choices attached to the saved question', async () => {
  const choice = {key: tid, name: 'Shepherd', view: {path:'/graph', parameter:'node', id:'one'}, kind: 'person', detail: 'Keeps the flock'}
  const other = {...choice, key: cid, view: {path:'/graph', parameter:'node', id:'two'}, detail: 'Ferryman'}
  const question = {surfaces:["build","plan"], question_turn: tid, mode:'choose', prompt:'Which Shepherd?', preview:'… → leads → Watch', consequence:'Choose a match to save this connection.', choices: [choice, other]}
  const message = {turn_id:tid, idempotency_key:tid, revision:2, sequence:1, status:'completed',
    user_text:'Connect', assistant_text:'Which one?', citation_preview:null, reply_object:null,
    authored_references:null, provenance:{world_id:'world',surface_id:'plan'}, user_question:question}
  const page = {schema:'dmb_active_conversation_messages_v4',world_id:'world',conversation_state:'active',
    conversation_id:cid,active_conversation_id:cid,pointer_revision:4,messages:[message],next_before_sequence:null}
  response(page)
  expect((await readActiveConversationMessages('world')).messages[0]?.user_question).toEqual(question)
  const first = {...choice, view:{path:'/build',parameter:'documentId',id:'one'}, kind:'excerpt'}
  const second = {...first, key:cid, detail:'Ferryman'}
  const shared = {...question, choices:[first, second]}
  response({...page, messages:[{...message,user_question:shared}]})
  expect((await readActiveConversationMessages('world')).messages[0]?.user_question).toEqual(shared)
  const key = 'ab123456-2222-4222-8222-222222222222'
  for (const patch of [{choices:[first, {...second, key:tid}]},
      {choices:[{...first,key}, {...second,key:key.toUpperCase()}]},
      {choices:[{...first,view:{...first.view,id:key}}, {...second,detail:first.detail,view:{...second.view,id:key.toUpperCase()}}]},
      {choices:[first, {...second, detail:'  Keeps  the FLOCK '}]},
      {choices:[first, {...second, detail:' '}]}, {surfaces:[]}, {surfaces:["other"]}, {question_turn:cid}, {choices:[choice, choice]}, {choices:[choice, {...other, view: {path:'/graph', parameter:'node', id:'one'}}]},
      {choices:[choice, {...other, href:'bad'}]}]) {
    response({...page, messages:[{...message, user_question:{...question,...patch}}]})
    await expect(readActiveConversationMessages('world')).rejects.toThrow()
  }
})

it('binds Undo to the saved Graph turn and rejects unverified replies', async () => {
  const {undoSavedAction, isConversationGraphWriteReceipt} = await import('./conversationLibraryApi');
  const undo = {operation_id: cid, receipt: '42'};
  const change = {before:null, after:'A → mentors → B', undo};
  const receipt = {node_id:'a', assertion_id:'relation', change};
  expect(isConversationGraphWriteReceipt(receipt)).toBe(true);
  expect(isConversationGraphWriteReceipt({...receipt,change:{...change,undo:{}}})).toBe(false);
  response({turn_id:tid, undo});
  await expect(undoSavedAction('world',cid,tid)).resolves.toEqual(undo);
  expect(authenticatedApiFetch).toHaveBeenCalledWith(
    '/api/live/agent/worlds/world/conversations/'+cid+'/turns/'+tid+'/undo', expect.objectContaining({method:'POST'}));
  response({turn_id:cid, undo});
  await expect(undoSavedAction('world',cid,tid)).rejects.toThrow('verify Undo');
});

it.each(['build', 'adventure'] as const)('throttles composer warming after a refresh and a failed hint on %s', async surface => {
  const {warmIdleConversation} = await import('./conversationLibraryApi');
  const page = {schema:'dmb_active_conversation_messages_v5',world_id:'world',conversation_state:'active',
    conversation_id:cid,active_conversation_id:cid,pointer_revision:4,messages:[],next_before_sequence:null} as const;
  const lastRead = {build: performance.now(), adventure: performance.now()};
  const active = {...page, messages: []};
  warmIdleConversation(active, lastRead, surface);
  lastRead.build -= 121000;
  lastRead.adventure -= 121000;
  warmIdleConversation({...active, active_conversation_id:null}, lastRead, surface);
  expect(authenticatedApiFetch).not.toHaveBeenCalled();
  vi.mocked(authenticatedApiFetch).mockRejectedValueOnce(new Error('offline'));
  warmIdleConversation(active, lastRead, surface);
  warmIdleConversation(active, lastRead, surface);
  expect(authenticatedApiFetch).toHaveBeenCalledTimes(1);
  expect(authenticatedApiFetch).toHaveBeenCalledWith(
    '/api/live/agent/worlds/world/conversations/active/messages?warm_conversation='+cid+'&warm_revision=4&warm_surface='+surface,
    {cache:'no-store',priority:'low'});
  const other = surface === 'build' ? 'adventure' : 'build';
  vi.mocked(authenticatedApiFetch).mockRejectedValueOnce(new Error('offline'));
  warmIdleConversation(active, lastRead, other);
  warmIdleConversation(active, lastRead, other);
  expect(authenticatedApiFetch).toHaveBeenCalledTimes(2);
  expect(authenticatedApiFetch).toHaveBeenLastCalledWith(
    expect.stringContaining('warm_surface='+other), {cache:'no-store',priority:'low'});
});
