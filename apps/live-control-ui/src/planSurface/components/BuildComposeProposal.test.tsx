import { createHash, webcrypto } from 'node:crypto';
import { canonical } from '../../shared/sourcePassageProtocol';
import {proposalReview} from '../../api/buildProposalReviewApi';
import { act, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react';
import { Fragment, useState } from 'react';
import { beforeEach, expect, it, vi } from 'vitest';
import * as api from '../../api/buildDocumentProposalApi';
import * as live from '../../api/liveApi';
import * as media from '../../media/PreparedBuildImage';
import type { WorldAgentConversationHistoryResponse } from '../../api/types';
import type { CapturedBuildInsertion, BuildComposeBridge } from '../../buildSurface/buildComposeBridge';
import { BuildComposeProposal, useBuildCompose } from './BuildComposeProposal';
vi.mock('../../api/buildProposalReviewApi',()=>({proposalReview:vi.fn()}));
vi.mock('../../api/buildDocumentProposalApi', () => ({ composeBuildProposal: vi.fn(), getBuildProposal: vi.fn(),
  getBuildProposalPrompt: vi.fn(), listBuildProposals: vi.fn(), reportBuildInsertion: vi.fn() }));
vi.mock('../../api/liveApi', () => ({ getWorldAgentConversationHistory: vi.fn(), postWorldAgentNewConversation: vi.fn(), getWorldAgentNewConversationStatus:vi.fn(), getWorldAgentTurnPrompt: vi.fn(), getAgentRelatedPage: vi.fn(), getAgentNativeBodyExcerpt: vi.fn() }));
const basis = { world_id: 'world', document_id: 'doc', registry_revision: 1, content_sha256: 'a'.repeat(64),
  draft_sha256: 'b'.repeat(64), editor_sha256: 'e'.repeat(64), visibility: 'internal' as const, caret: 1, draft_generation: 0, selection_generation: 0 };
const history: WorldAgentConversationHistoryResponse = { schema: 'dmb_agent_conversation_history_v1', world_id: 'world', conversation_state: 'active',
  conversation_id: 'conversation', active_conversation_id: 'conversation', pointer_revision: 1, turns: [], next_before_sequence: null };
const captured = { basis, draftMarkdown: '# Edge', editorJson: '{}', editor: {} } as CapturedBuildInsertion;
function receipt(request?: api.BuildProposalRequest): api.BuildProposalRecord {
  return { schema_version: 'dmb_build_document_proposal_v1', action_id: request?.idempotency_key ?? 'action',
    reservation: request ?? { idempotency_key: 'action', conversation_id: 'conversation', expected_pointer_revision: 1, basis: {...basis}, instruction: 'Create a table' },
    request_fingerprint: 'c'.repeat(64), after_turn_sequence: 0, revision: 5, state: 'proposed', created_at: '', updated_at: '', claim_expires_at: '',
    authorization: null, failure_code: null, inserted_in_draft: false,
    proposal: { replacement_markdown: '| NPC | Job |\n| --- | --- |\n| Nella | Baker |', summary: 'Proposed NPC', assumptions: ['Invented'] } };
}
it('reopens only the exact proposal quotation from its bound saved revision', async () => {
  vi.stubGlobal('crypto', webcrypto);
  try {
    const record = receipt();
    record.reservation.origin = {client_turn_id: 'client-turn', durable_turn_id: 'durable-turn',
      turn_attempt: 1, broker_operation_id: 'operation', arguments_sha256: 'c'.repeat(64)};
    const quote = 'The linen inventory lists six towels.';
    const markdown = `Other inventory.\n\n${quote}\n\nUnrelated footer.`;
    const page = {world_id: 'world', document_id: 'linen', registry_revision: 2,
      title: 'Linen inventory', visibility: 'internal' as const,
      content_sha256: 'c5b751f1e4919f82914a917f811ff621ef00753c4a0e8a7da3ccf4085ab68d9b'};
    record.proposal!.citations = [{read_id: 'read', page, quote, supports: '| Nella | Baker |'}];
    vi.mocked(live.getAgentRelatedPage).mockResolvedValue({schema: 'dmb_agent_related_page_read_v1',
      world_id: 'world', turn_id: 'durable-turn', read_id: 'read', page, markdown});
    render(<BuildComposeProposal record={record}/>);
    fireEvent.click(screen.getByRole('button', {name: 'Read Linen inventory · saved revision 2'}));
    expect(await screen.findByText(quote)).toBeTruthy();
    expect(screen.queryByText('Unrelated footer.')).toBeNull();
    expect(live.getAgentRelatedPage).toHaveBeenCalledWith('world', 'durable-turn', 'read');
  } finally {
    vi.unstubAllGlobals();
  }
});


it('reopens the proposal recap from the original turn and section', async () => {
  const record = receipt();
  record.reservation.origin = {client_turn_id: 'client-turn', durable_turn_id: 'durable-turn',
    turn_attempt: 1, broker_operation_id: 'operation', arguments_sha256: 'c'.repeat(64)};
  const quote = 'Stafl offered his help at the inn.';
  const citation = {excerpt_handle: 'body0', read_event_id: 'read', section_id: 'section',
    excerpt_sha256: 'b'.repeat(64), quote, supports: 'Stafl offered help.'};
  record.proposal!.recap_citations = [citation];
  vi.mocked(live.getAgentNativeBodyExcerpt).mockResolvedValue({
    world_id: 'world', turn_id: 'durable-turn', citation_index: 0, citation, content: quote,
  } as Awaited<ReturnType<typeof live.getAgentNativeBodyExcerpt>>);
  render(<BuildComposeProposal record={record}/>);
  fireEvent.click(screen.getByRole('button', {name: 'Read recap excerpt'}));
  expect(await screen.findByText(quote)).toBeTruthy();
  expect(live.getAgentNativeBodyExcerpt).toHaveBeenCalledWith('world', 'durable-turn', 0);
});

let bridge: BuildComposeBridge;
beforeEach(() => {
  vi.resetAllMocks();window.localStorage.clear();window.sessionStorage.clear();
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:vi.fn((_name:string,optionOrWork:unknown,work?:((lock:unknown)=>unknown))=>
    work ? work({}) : (optionOrWork as ()=>unknown)())}});
  bridge = { captureContext:vi.fn(async()=>({schema:'dmb_build_draft_snapshot_v1' as const,
    world_id:basis.world_id,document_id:basis.document_id,registry_revision:basis.registry_revision,
    content_sha256:basis.content_sha256,visibility:basis.visibility,draft_markdown:captured.draftMarkdown,
    draft_sha256:basis.draft_sha256,editor_sha256:basis.editor_sha256,draft_generation:basis.draft_generation})), capture: vi.fn().mockResolvedValue(captured), restore: vi.fn().mockResolvedValue(captured), insert: vi.fn(), insertProposal: vi.fn(), prepareProposal:vi.fn(), applyPrepared:vi.fn(), inspectProposal:vi.fn(), saveProposal:vi.fn() };
  vi.mocked(api.listBuildProposals).mockResolvedValue([]);
  vi.spyOn(media, 'listPreparedImages').mockResolvedValue([]);
  vi.mocked(api.composeBuildProposal).mockImplementation(async request => receipt(request));
  vi.mocked(api.reportBuildInsertion).mockImplementation(async (_world, record) => ({ ...record, inserted_in_draft: true }));
});
it('does not refetch conversation sidecars for turn lifecycle changes, but refreshes on explicit request or conversation change', async () => {
  const firstHistory = { ...history, turns: [{ turn_id: 'turn-1', sequence: 1, lifecycle_status: 'running' }] } as WorldAgentConversationHistoryResponse;
  const hook = renderHook(({ snapshot }) => useBuildCompose({ worldId: 'world', pageDocumentId:'doc', history: snapshot, bridge, enabled: true, onHistory: vi.fn() }),
    { initialProps: { snapshot: firstHistory } });
  await waitFor(() => {
    expect(api.listBuildProposals).toHaveBeenCalledTimes(1);
    expect(media.listPreparedImages).toHaveBeenCalledTimes(1);
  });

  act(() => hook.rerender({ snapshot: { ...firstHistory, turns: [{ ...firstHistory.turns[0], lifecycle_status: 'completed' }] } }));
  expect(api.listBuildProposals).toHaveBeenCalledTimes(1);
  expect(media.listPreparedImages).toHaveBeenCalledTimes(1);

  act(() => hook.result.current.refresh());
  await waitFor(() => {
    expect(api.listBuildProposals).toHaveBeenCalledTimes(2);
    expect(media.listPreparedImages).toHaveBeenCalledTimes(2);
  });

  act(() => hook.rerender({ snapshot: { ...firstHistory, conversation_id: 'conversation-next', active_conversation_id: 'conversation-next' } }));
  await waitFor(() => {
    expect(api.listBuildProposals).toHaveBeenCalledTimes(3);
    expect(media.listPreparedImages).toHaveBeenCalledTimes(3);
  });
});
it('shows generated prose inline and exposes the existing page-owned review', async () => {
  const hook = renderHook(() => useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
  await act(async()=>{await hook.result.current.submit('Create a table');});
  render(<>{hook.result.current.items.map(item=>item.element)}</>);
  expect(screen.getByRole('button',{name:'Review suggestion on page'})).toBeInTheDocument();
  expect(screen.getByRole('table')).toBeInTheDocument();
  expect(hook.result.current.pageElement).not.toBeNull();
  expect(api.composeBuildProposal).toHaveBeenCalledTimes(1);
});
it('opens the first durable World conversation before composing', async () => {
  vi.mocked(live.postWorldAgentNewConversation).mockResolvedValue({ schema: 'dmb_agent_new_conversation_response_v1', world_id: 'world',
    conversation_id: 'conversation', active_conversation_id: 'conversation', pointer_revision: 1 });
  vi.mocked(live.getWorldAgentConversationHistory).mockResolvedValue(history);
  const hook = renderHook(() => {
    const [value, setValue] = useState<WorldAgentConversationHistoryResponse>({ ...history, conversation_id: null, active_conversation_id: null, pointer_revision: 0, conversation_state: 'absent' });
    return useBuildCompose({ worldId: 'world', pageDocumentId:'doc', history: value, bridge, enabled: true, onHistory: setValue });
  });
  await act(async () => { await hook.result.current.submit('Create a table'); });
  expect(live.postWorldAgentNewConversation).toHaveBeenCalledTimes(1);
  expect(api.composeBuildProposal).toHaveBeenCalledWith(expect.objectContaining({ conversation_id: 'conversation', expected_pointer_revision: 1 }));
  expect(hook.result.current.items).toHaveLength(1);
});
it('does not replay an uncertain provider operation', async () => {
  vi.mocked(api.composeBuildProposal).mockRejectedValue(new Error('Unknown outcome'));
  vi.mocked(api.getBuildProposal).mockResolvedValue({ ...receipt(), state: 'unknown', proposal: null });
  const hook = renderHook(() => useBuildCompose({ worldId: 'world', pageDocumentId:'doc', history, bridge, enabled: true, onHistory: vi.fn() }));
  await act(async () => { await hook.result.current.submit('Create a table'); });
  expect(api.composeBuildProposal).toHaveBeenCalledTimes(1);
  expect(api.getBuildProposal).toHaveBeenCalledTimes(1);
  expect(hook.result.current.error).toContain('Unknown outcome');
});
it('discards an old result after World A → B → A', async () => {
  let finish!: (value: api.BuildProposalRecord) => void;
  let request!: api.BuildProposalRequest;
  vi.mocked(api.composeBuildProposal).mockImplementation(value => { request = value; return new Promise(resolve => { finish = resolve; }); });
  const hook = renderHook(({ world }) => useBuildCompose({ worldId: world, pageDocumentId:'doc', history: { ...history, world_id: world }, bridge, enabled: true, onHistory: vi.fn() }), { initialProps: { world: 'world' } });
  let pending!: Promise<boolean>;
  act(() => { pending = hook.result.current.submit('Create a table'); });
  await waitFor(() => expect(api.composeBuildProposal).toHaveBeenCalledTimes(1));
  hook.rerender({ world: 'foreign' }); hook.rerender({ world: 'world' });
  await act(async () => { finish(receipt(request)); await pending; });
  expect(hook.result.current.items).toHaveLength(0);
});
it('keeps reopened proposals readable without executable editor authority', () => {
  render(<BuildComposeProposal record={receipt()} />);
  expect(screen.getByRole('table')).toHaveTextContent('Nella');
  expect(screen.queryByRole('button', { name: 'Insert into page' })).not.toBeInTheDocument();
});

it.each([true, false])('places a Harness proposal after its requesting turn when loaded: %s', async matching => {
  const record = receipt();
  record.after_turn_sequence = 4;
  record.reservation.origin = {client_turn_id: 'client', durable_turn_id: 'requesting-turn', turn_attempt: 1,
    broker_operation_id: 'operation', arguments_sha256: 'a'.repeat(64)};
  vi.mocked(api.listBuildProposals).mockResolvedValue([record]);
  const loaded = {...history, turns: [{turn_id: matching ? 'requesting-turn' : 'unrelated-turn', sequence: 5}]} as WorldAgentConversationHistoryResponse;
  const hook = renderHook(() => useBuildCompose({worldId: 'world', pageDocumentId:'doc', history: loaded, bridge, enabled: true, onHistory: vi.fn()}));
  await waitFor(() => expect(hook.result.current.items).toHaveLength(1));
  expect(hook.result.current.items[0].afterSequence).toBe(matching ? 5 : 4);
  render(<>{hook.result.current.items[0].element}</>);
  expect(screen.queryByText('Writing details')).not.toBeInTheDocument();
  expect(screen.getByRole('button',{name:'Review suggestion on page'})).toBeInTheDocument();
});

it('keeps a historical proposal readable without manufacturing an original anchor', async () => {
  const old = receipt(); delete old.reservation.basis.editor_sha256;
  vi.mocked(api.listBuildProposals).mockResolvedValue([old]);
  const hook = renderHook(() => useBuildCompose({ worldId: 'world', pageDocumentId:'doc', history, bridge, enabled: true, onHistory: vi.fn() }));
  await waitFor(() => expect(hook.result.current.items).toHaveLength(1));
  render(<>{hook.result.current.items.map(item => item.element)}</>);
  const details=screen.getByText('Earlier page suggestion').closest('details')!;
  details.open=true;fireEvent(details,new Event('toggle'));
  expect(screen.getByRole('table')).toHaveTextContent('Nella');
  expect(screen.queryByRole('button', {name: /Insert/})).not.toBeInTheDocument();
  expect(bridge.restore).not.toHaveBeenCalled();
});

it('reopens the author-reviewed text separately from original generated prose',async()=>{
 const record=receipt();record.inserted_in_draft=true;
 vi.mocked(api.listBuildProposals).mockResolvedValue([record]);
 vi.mocked(proposalReview).mockResolvedValue({schema:'dmb_build_proposal_review_v2',world_id:'world',action_id:'action',reservation_sha256:record.request_fingerprint,
  placement_caret:1,revision:4,state:'applied',markdown:'The author’s retained review edit.',markdown_sha256:'a'.repeat(64),apply:null,updated_at:''});
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));
 render(<>{hook.result.current.items.map(item=>item.element)}</>);
 expect(hook.result.current.pageElement).toBeNull();expect(proposalReview).not.toHaveBeenCalled();
 const details=screen.getByText('Kept page suggestion').closest('details')!;details.open=true;fireEvent(details,new Event('toggle'));
 expect(await screen.findByText('The author’s retained review edit.')).toBeInTheDocument();
 expect(screen.queryByText('Authored suggestion for your page')).not.toBeInTheDocument();
});

it('stages only the current page and reuses the same World proposal read across page navigation',async()=>{
 const first=receipt();first.action_id='first';first.created_at='2026-10-23T00:00:00Z';
 const second=receipt();second.action_id='second';second.created_at='2026-10-23T00:01:00Z';second.reservation={...second.reservation,basis:{...second.reservation.basis,document_id:'other'}};
 vi.mocked(api.listBuildProposals).mockResolvedValue([first,second]);
 const hook=renderHook(({doc})=>useBuildCompose({worldId:'world',pageDocumentId:doc,history,bridge,enabled:true,onHistory:vi.fn()}),{initialProps:{doc:'doc' as string|null}});
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(2));
 expect((hook.result.current.pageElement as React.ReactElement<{record:api.BuildProposalRecord}>).props.record.action_id).toBe('first');
 const view=render(<>{hook.result.current.items.map(item=>item.element)}</>);
 fireEvent.click(screen.getByRole('button',{name:'Review suggestion on page'}));
 hook.rerender({doc:'other'});
 expect((hook.result.current.pageElement as React.ReactElement<{record:api.BuildProposalRecord}>).props.record.action_id).toBe('second');
 expect(api.listBuildProposals).toHaveBeenCalledTimes(1);
 hook.rerender({doc:null});expect(hook.result.current.pageElement).toBeNull();view.unmount();
});

it('hands explicit review to the page and requests conversation collapse',async()=>{
 vi.mocked(api.listBuildProposals).mockResolvedValue([receipt()]);const collapse=vi.fn();
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn(),onReviewOnPage:collapse}));
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));render(<>{hook.result.current.items.map(item=>item.element)}</>);
 fireEvent.click(screen.getByRole('button',{name:'Review suggestion on page'}));expect(collapse).toHaveBeenCalledTimes(1);
 expect((hook.result.current.pageElement as React.ReactElement<{requestKey:number}>).props.requestKey).toBe(1);
});


it('initializes the first conversation once and retains read context independently of write placement',async()=>{
 const active={...history,conversation_id:'11111111-1111-4111-8111-111111111111',active_conversation_id:'11111111-1111-4111-8111-111111111111'};
 const empty={...history,conversation_state:'absent' as const,conversation_id:null,active_conversation_id:null,pointer_revision:0};
 const onHistory=vi.fn();
 vi.mocked(live.postWorldAgentNewConversation).mockResolvedValue({schema:'dmb_agent_new_conversation_response_v1',world_id:'world',
  conversation_id:active.conversation_id,active_conversation_id:active.conversation_id,pointer_revision:active.pointer_revision});
 vi.mocked(live.getWorldAgentConversationHistory).mockResolvedValue(active);
 vi.mocked(bridge.capture).mockRejectedValue(new Error('Page is read-only'));
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:empty,bridge,enabled:true,onHistory}));
 let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn('22222222-2222-4222-8222-222222222222',true);});
 expect(bridge.capture).not.toHaveBeenCalled();
 expect(prepared?.draftContext?.snapshot.draft_markdown).toBe('# Edge');
 expect(prepared?.capability).toBeUndefined();
 expect(prepared?.draftContext?.conversation_id).toBe(active.conversation_id);
 expect(onHistory).toHaveBeenCalledWith(active);
 expect(live.postWorldAgentNewConversation).toHaveBeenCalledTimes(1);
 expect(localStorage.getItem('dmb:build-initial-conversation:world')).toBeNull();
});

it('recovers an uncertain first-conversation command using its original identity',async()=>{
 const empty={...history,conversation_state:'absent' as const,conversation_id:null,active_conversation_id:null,pointer_revision:0};
 const active={...history,conversation_id:'11111111-1111-4111-8111-111111111111',active_conversation_id:'11111111-1111-4111-8111-111111111111'};
 vi.mocked(live.postWorldAgentNewConversation).mockRejectedValueOnce(new Error('Acknowledgment lost')).mockResolvedValueOnce({schema:'dmb_agent_new_conversation_response_v1',world_id:'world',
  conversation_id:active.conversation_id,active_conversation_id:active.conversation_id,pointer_revision:active.pointer_revision});
 vi.mocked(live.getWorldAgentConversationHistory).mockResolvedValue(active);
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:empty,bridge,enabled:true,onHistory:vi.fn()}));
 const first='22222222-2222-4222-8222-222222222222',second='33333333-3333-4333-8333-333333333333';
 vi.mocked(live.getWorldAgentNewConversationStatus).mockResolvedValue({schema:'dmb_agent_new_conversation_status_v1',world_id:'world',
  command_id:first,command_kind:'new',expected_pointer_revision:0,expected_active_conversation_id:null,request_fingerprint:'a'.repeat(64),status:'confirmed',
  receipt:{schema:'dmb_agent_new_conversation_receipt_v1',conversation_id:active.conversation_id,active_conversation_id:active.conversation_id,pointer_revision:active.pointer_revision,recorded_at:'now'}});
 await act(async()=>{await expect(hook.result.current.prepareHarnessTurn(first,true)).rejects.toThrow('Acknowledgment lost');});
 expect(JSON.parse(localStorage.getItem('dmb:build-initial-conversation:world')!).command_id).toBe(first);
 await act(async()=>{await hook.result.current.prepareHarnessTurn(second,true);});
 expect(vi.mocked(live.postWorldAgentNewConversation).mock.calls.map(call=>call[1].command_id)).toEqual([first]);
 expect(live.getWorldAgentNewConversationStatus).toHaveBeenCalledWith('world',expect.objectContaining({command_id:first}));
 expect(localStorage.getItem('dmb:build-initial-conversation:world')).toBeNull();
});


it('retires an absent old initializer after the World pointer advances instead of locking Send',async()=>{
 const empty={...history,conversation_state:'absent' as const,conversation_id:null,active_conversation_id:null,pointer_revision:4};
 const command={schema:'dmb_agent_new_conversation_v1',command_id:'22222222-2222-4222-8222-222222222222',expected_pointer_revision:0,expected_active_conversation_id:null};
 localStorage.setItem('dmb:build-initial-conversation:world',JSON.stringify(command));
 vi.mocked(live.getWorldAgentNewConversationStatus).mockResolvedValue({schema:'dmb_agent_new_conversation_status_v1',world_id:'world',
  command_id:command.command_id,command_kind:'new',expected_pointer_revision:0,expected_active_conversation_id:null,request_fingerprint:'a'.repeat(64),status:'absent',receipt:null});
 vi.mocked(live.getWorldAgentConversationHistory).mockResolvedValue(empty);
 const onHistory=vi.fn();
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:empty,bridge,enabled:true,onHistory}));
 await act(async()=>{await expect(hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333333',true)).rejects.toThrow('active conversation changed');});
 expect(localStorage.getItem('dmb:build-initial-conversation:world')).toBeNull();
 expect(onHistory).toHaveBeenCalledWith(empty);
 expect(live.postWorldAgentNewConversation).not.toHaveBeenCalled();
});


it('retires live construction across navigation and marks lost delivery incomplete without replay',async()=>{
 const progress={schema:'dmb_build_construction_v1' as const,action_id:'action',reservation_sha256:'c'.repeat(64),conversation_id:'conversation',basis,
  origin:{client_turn_id:'client',durable_turn_id:'durable',turn_attempt:1,broker_operation_id:'op:1',arguments_sha256:'d'.repeat(64)},provider_attempt_id:'provider',sequence:1,status:'building' as const,markdown:'| Name |\n| --- |\n| Nia |\n'};
 const hook=renderHook(({doc})=>useBuildCompose({worldId:'world',pageDocumentId:doc,sourceKey:doc,history,bridge,enabled:true,onHistory:vi.fn()}),{initialProps:{doc:'doc'}});
 await act(async()=>{hook.result.current.observeConstruction({...progress,basis:{...basis,document_id:'foreign'}});});
 expect(hook.result.current.pageElement).toBeNull();
 act(()=>hook.result.current.observeConstruction(progress));
 expect(hook.result.current.pageElement?.props.progress.status).toBe('building');
 act(()=>hook.result.current.finishConstruction('action'));
 expect(hook.result.current.pageElement?.props.progress.status).toBe('incomplete');
 expect(hook.result.current.pageElement?.props.onVisible).toBeUndefined();
 expect(api.composeBuildProposal).not.toHaveBeenCalled();
 hook.rerender({doc:'other'});expect(hook.result.current.pageElement).toBeNull();
 hook.rerender({doc:'doc'});expect(hook.result.current.pageElement).toBeNull();
});


it('does not resurrect a live preview after leaving and returning to its conversation',async()=>{
 const progress={schema:'dmb_build_construction_v1' as const,action_id:'action',reservation_sha256:'c'.repeat(64),conversation_id:'conversation',basis,
  origin:{client_turn_id:'client',durable_turn_id:'durable',turn_attempt:1,broker_operation_id:'op:1',arguments_sha256:'d'.repeat(64)},provider_attempt_id:'provider',sequence:1,status:'building' as const,markdown:'| Name |\n| --- |\n| Nia |\n'};
 const hook=renderHook(({snapshot})=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:snapshot,bridge,enabled:true,onHistory:vi.fn()}),{initialProps:{snapshot:history}});
 act(()=>hook.result.current.observeConstruction(progress));expect(hook.result.current.pageElement).not.toBeNull();
 hook.rerender({snapshot:{...history,conversation_id:'older'}});expect(hook.result.current.pageElement).toBeNull();
 hook.rerender({snapshot:history});expect(hook.result.current.pageElement).toBeNull();
});

it('keeps durable review identity through its own committed revision while retiring a foreign page',async()=>{
 vi.mocked(api.listBuildProposals).mockResolvedValue([receipt()]);
 const hook=renderHook(({sourceKey,pageDocumentId})=>useBuildCompose({worldId:'world',pageDocumentId,sourceKey,history,bridge,enabled:true,onHistory:vi.fn()}),{initialProps:{sourceKey:'doc:revision1',pageDocumentId:'doc'}});
 await waitFor(()=>expect(hook.result.current.pageElement).not.toBeNull());
 const first=hook.result.current.pageElement as React.ReactElement<{sourceKey:string}>;
 hook.rerender({sourceKey:'doc:revision2:committed-hash',pageDocumentId:'doc'});
 const after=hook.result.current.pageElement as React.ReactElement<{sourceKey:string}>;
 expect(after.key).toBe(first.key);expect(after.props.sourceKey).toBe(first.props.sourceKey);
 hook.rerender({sourceKey:'foreign:revision1',pageDocumentId:'foreign'});expect(hook.result.current.pageElement).toBeNull();
});


it('opens exact superseded receipts from the saved suggestion without new generation or placement',async()=>{
 const record=receipt();record.inserted_in_draft=true;
 vi.mocked(api.listBuildProposals).mockResolvedValue([record]);
 const oldApply={placement_caret:1,apply_id:'prior-apply',before_editor_sha256:'e'.repeat(64),before_draft_sha256:'b'.repeat(64),
   after_editor_sha256:'f'.repeat(64),after_draft_sha256:'d'.repeat(64),reviewed_sha256:'c'.repeat(64)};
 vi.mocked(proposalReview).mockResolvedValue({schema:'dmb_build_proposal_review_v3',world_id:'world',action_id:'action',reservation_sha256:record.request_fingerprint,
   placement_caret:1,revision:9,state:'applied',markdown:'Current kept text.',markdown_sha256:'a'.repeat(64),apply:oldApply,updated_at:'',
   retired_placements:[{basis,markdown:'Earlier edited text.',markdown_sha256:'c'.repeat(64),apply:oldApply,command_id:null,disposition:'superseded_unresolved'}]});
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));
 render(<>{hook.result.current.items.map(item=>item.element)}</>);
 expect(proposalReview).not.toHaveBeenCalled();
 const kept=screen.getByText('Kept page suggestion').closest('details')!;kept.open=true;fireEvent(kept,new Event('toggle'));
 const attempts=(await screen.findByText('Earlier insertion attempts · 1')).closest('details')!;attempts.open=true;fireEvent(attempts,new Event('toggle'));
 expect(screen.getByText(/Superseded · outcome unresolved/)).toHaveTextContent('Page version 1');
 expect(screen.getByText('Earlier edited text.')).toBeInTheDocument();
 const exact=screen.getByText('Exact placement and receipt').closest('details')!;exact.open=true;fireEvent(exact,new Event('toggle'));
 expect(exact).toHaveTextContent('prior-apply');expect(exact).toHaveTextContent('before_editor_sha256');
 expect(bridge.restore).not.toHaveBeenCalled();expect(api.composeBuildProposal).not.toHaveBeenCalled();
});

it('retires only the matching plan preview after validated terminal handling',async()=>{
 const progress={schema:'dmb_build_plan_construction_v1' as const,placement_id:'placement',basis,world_id:'world',conversation_id:'conversation',client_turn_id:'client',durable_turn_id:'turn',turn_attempt:1,working_snapshot_sha256:'a'.repeat(64),provider_attempt_id:'provider',sequence:1,status:'building' as const,steps:[{text:'Discuss the hinge.',kind:'discuss' as const}]};
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
 await act(async()=>{});
 act(()=>hook.result.current.observeConstruction(progress));expect(hook.result.current.pageElement?.props.progress.steps).toEqual(progress.steps);
 expect(hook.result.current.pageElement?.props.onVisible).toBeUndefined();
 act(()=>hook.result.current.completePlanConstruction('foreign'));expect(hook.result.current.pageElement).not.toBeNull();
 act(()=>hook.result.current.completePlanConstruction('client'));expect(hook.result.current.pageElement).toBeNull();
 expect(api.composeBuildProposal).not.toHaveBeenCalled();expect(bridge.insert).not.toHaveBeenCalled();
});

it('captures real work-plan NodeSelection as discussion context without inventing a caret',async()=>{
 const {Editor}=await import('@tiptap/core');
 const {webcrypto}=await import('node:crypto');vi.stubGlobal('crypto',webcrypto);
 const {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS}=await import('../../tiptap/MarkdownEditorCore');
 const {createBuildComposeBridge}=await import('../../buildSurface/buildComposeBridge');
 const {workPlanFence}=await import('../../surface/workPlans/workPlanReference');
 const reference={schema:'dmb_surface_work_plan_ref_v1' as const,world_id:'world',document_id:'doc',conversation_id:'11111111-1111-4111-8111-111111111111',source_turn_id:'22222222-2222-4222-8222-222222222222',source_answer_sha256:'a'.repeat(64),title:'Work plan'};
 const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:{type:'doc',content:[{type:'surfaceWorkPlan',attrs:{source:workPlanFence(reference)}},{type:'paragraph',content:[{type:'text',text:'Covered cedar box.'}]}]}});
 editor.commands.setNodeSelection(0);
 const changed=vi.fn();const realBridge=createBuildComposeBridge(()=>({editor,worldId:'world',documentId:'doc',revision:1,contentSha256:'a'.repeat(64),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true}),changed);
 const capture=vi.spyOn(realBridge,'capture');
 try{
  await expect(realBridge.capture()).rejects.toThrow('Select a text passage');capture.mockClear();
  const before=JSON.stringify(editor.getJSON());
  const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge:realBridge,enabled:true,onHistory:vi.fn()}));
  let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
  await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333333',true);});
  expect(capture).not.toHaveBeenCalled();expect(prepared?.capability).toBeUndefined();
  expect(prepared?.draftContext?.snapshot.draft_markdown).toContain('Covered cedar box.');
  expect(editor.state.selection.constructor.name).toBe('NodeSelection');
  expect(JSON.stringify(editor.getJSON())).toBe(before);expect(changed).not.toHaveBeenCalled();hook.unmount();
 }finally{editor.destroy();}
});


it('captures the nearest saved image above selected text and offers only the passage', async () => {
  const {Editor} = await import('@tiptap/core');
  const {webcrypto} = await import('node:crypto');
  vi.stubGlobal('crypto', webcrypto);
  const {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS} = await import('../../tiptap/MarkdownEditorCore');
  const {createBuildComposeBridge} = await import('../../buildSurface/buildComposeBridge');
  const {markdownToTiptapDoc} = await import('../../tiptap/markdown/markdownToTiptap');
  const artwork = '11111111-1111-4111-8111-111111111111';
  const map = '22222222-2222-4222-8222-222222222222';
  const markdown = [
    '![Earlier artwork](dmb-media:' + artwork + ')',
    '![Saved map](dmb-media:' + map + ')',
    '## Map plan', 'Original layout.', '## Origin',
  ].join('\n\n');
  const doc = markdownToTiptapDoc(markdown).doc;
  const headingIndex = doc.content!.findIndex(node => node.type === 'heading');
  doc.content!.splice(headingIndex, 0, {
    type: 'heading', attrs: {level: 2}, content: [{type: 'text', text: '  '}],
  });
  const editor = new Editor({extensions: DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, content: doc});
  const realBridge = createBuildComposeBridge(() => ({
    editor, worldId:'world', documentId:'doc', revision:1, contentSha256:'a'.repeat(64),
    visibility:'internal', draftGeneration:0, selectionGeneration:0, canEdit:true,
  }), vi.fn());
  try {
    const hook = renderHook(() => useBuildCompose({
      worldId:'world', pageDocumentId:'doc', history, bridge:realBridge, enabled:true, onHistory:vi.fn(),
    }));
    const positions = new Map<string, number>();
    editor.state.doc.descendants((node, pos) => {
      if (node.isTextblock) positions.set(node.textContent, pos + 1);
    });
    editor.commands.setTextSelection({from:positions.get('Map plan')!,
      to:positions.get('Original layout.')! + 'Original layout.'.length});
    const prepared = await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333333', false, false, true);
    expect(prepared.capability?.reference_image_id).toBe(map);
    expect(prepared.capability?.basis.selection?.text).toBe('Map plan\nOriginal layout.');
    expect(prepared.capability?.page_body_offer).toBeUndefined();
    expect(prepared.capability?.page_end_offer).toBeUndefined();
    hook.unmount();
  } finally {
    editor.destroy();
  }
});

it('carries the frozen page-end offer through ordinary chat preparation without moving the caret',async()=>{
 const frozen={...captured,pageEndOffer:{end:83}};
 vi.mocked(bridge.capture).mockResolvedValue(frozen);
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
 let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333333');});
 expect(prepared?.capability?.page_end_offer).toEqual({end:83});
 expect(prepared?.capability?.basis).toEqual(captured.basis);
 expect(prepared?.capability?.basis.caret).toBe(1);
 expect(prepared?.draftContext?.snapshot.draft_markdown).toBe('# Edge');
});

it('prepares ordinary Build Send with a selected image and no prose insertion authority', async () => {
 const selectedBridge:BuildComposeBridge = {
   ...bridge,
   capture:vi.fn().mockRejectedValue(new Error('Select a text passage to revise')),
   captureImageMoves:vi.fn().mockReturnValue({offers:[],selected:'image1'}),
   captureImageMoveTurn:vi.fn().mockResolvedValue({
     basis:{...captured.basis,draft_sha256:captured.basis.content_sha256},
     editor_json:captured.editorJson, author_selected_block_id:'selected-map',
     conversation_id:history.conversation_id,expected_pointer_revision:history.pointer_revision,
   }),
 };
 const hook = renderHook(() => useBuildCompose({worldId:'world',pageDocumentId:'doc',
   history,bridge:selectedBridge,enabled:true,onHistory:vi.fn()}));
 let prepared: Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>> | undefined;
 await act(async () => {
   prepared = await hook.result.current.prepareHarnessTurn(
     '33333333-3333-4333-8333-333333333333', false, false, false, undefined, true, true,
   );
 });
 expect(prepared?.imageMoveCapture?.author_selected_block_id).toBe('selected-map');
 expect(prepared?.capability).toBeUndefined();
 expect(selectedBridge.captureImageMoveTurn).toHaveBeenCalledWith(history.conversation_id,history.pointer_revision);
});

it.each(['eligible', 'unsupported', 'selected'] as const)(
 'prepares contextual Send without surrendering the original caret or explicit selection (%s)', async mode => {
  const eligible = mode === 'eligible';
  const selection = mode === 'selected' ? {end: 5, text: 'Edge'} : undefined;
  const frozen = {...captured, ...(eligible ? {contextualProse: true as const} : {}),
    basis: {...captured.basis, ...(selection ? {selection} : {})}};
  vi.mocked(bridge.capture).mockResolvedValue(frozen);
  const hook = renderHook(() => useBuildCompose({worldId:'world', pageDocumentId:'doc',
    history, bridge, enabled:true, onHistory:vi.fn()}));
  let prepared: Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>> | undefined;
  await act(async () => {
    prepared = await hook.result.current.prepareHarnessTurn(
      '33333333-3333-4333-8333-333333333333', false, false, false, undefined, true,
    );
  });
  expect(prepared?.draftContext?.snapshot.draft_markdown).toBe(captured.draftMarkdown);
  if (mode === 'unsupported') {
    expect(prepared?.capability).toBeUndefined();
  } else {
    expect(prepared?.capability?.basis).toEqual(frozen.basis);
    expect(prepared?.capability?.boundary_editor_json).toBe(eligible ? frozen.editorJson : undefined);
  }
});

it('sends an empty-page capture without a fabricated paragraph catalog',async()=>{
 const blank={...captured,emptyPage:true as const,draftMarkdown:'\n'};
 vi.mocked(bridge.capture).mockResolvedValue(blank);
 vi.mocked(bridge.captureContext).mockResolvedValue({...await bridge.captureContext(),draft_markdown:'\n'});
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
 let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333333',false,false,false,undefined,true);});
 expect(prepared?.capability?.basis).toEqual(blank.basis);
 expect(prepared?.capability?.draft_markdown).toBe('\n');
 expect(prepared?.capability?.boundary_editor_json).toBeUndefined();
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333334',true,false,false,undefined,true);});
 expect(prepared?.capability).toBeUndefined();
});

it('prepares ordinary Send from the real empty editor bridge',async()=>{
 const {Editor}=await import('@tiptap/core');
 const {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS}=await import('../../tiptap/MarkdownEditorCore');
 const {PAGE_COMPOSER_EXTENSIONS}=await import('../../tiptap/pageComposer/PageRow');
 const {createBuildComposeBridge}=await import('../../buildSurface/buildComposeBridge');
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:'<p></p>'});
 try {
  const actual=createBuildComposeBridge(()=>({editor,worldId:'world',documentId:'doc',revision:1,
   contentSha256:'a'.repeat(64),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:''}),vi.fn());
  const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge:actual,enabled:true,onHistory:vi.fn()}));
  let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
  await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333333',false,false,false,undefined,true);});
  expect(prepared?.capability?.draft_markdown.trim()).toBe('');
  expect(prepared?.capability?.basis).toMatchObject({world_id:'world',document_id:'doc',caret:1});
  expect(prepared?.capability?.boundary_editor_json).toBeUndefined();
  expect(prepared?.capability?.page_body_offer).toEqual({end:editor.state.doc.content.size});
  expect(prepared?.capability?.page_end_offer).toEqual({end:editor.state.doc.content.size});
 } finally {editor.destroy();}
});

it('keeps a generated suggestion readable after insertion without offering another insertion',async()=>{
 vi.mocked(api.listBuildProposals).mockResolvedValue([{...receipt(),inserted_in_draft:true}]);
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));
 render(<>{hook.result.current.items.map(item=>item.element)}</>);
 expect(screen.getByRole('table')).toHaveTextContent('Nella');expect(screen.getByText('Inserted into the draft.')).toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Review suggestion on page'})).not.toBeInTheDocument();
 expect(bridge.insertProposal).not.toHaveBeenCalled();expect(api.composeBuildProposal).not.toHaveBeenCalled();
});

it('reads proposal prose without granting Build writes or loading image sidecars', async () => {
 const record=receipt();
 record.reservation.origin={client_turn_id:'client',durable_turn_id:'requesting-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'a'.repeat(64)};
 vi.mocked(api.listBuildProposals).mockResolvedValue([record]);
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:false,readHistory:true,onHistory:vi.fn()}));
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));
 render(<>{hook.result.current.items.map(item=><div key={item.key}>{item.element}</div>)}</>);
 expect(screen.getByRole('table')).toHaveTextContent('Nella');
 expect(hook.result.current.items[0].originTurnId).toBe('requesting-turn');
 expect(screen.queryByRole('button',{name:'Review suggestion on page'})).not.toBeInTheDocument();
 expect(hook.result.current.pageElement).toBeNull();
 expect(media.listPreparedImages).not.toHaveBeenCalled();
 await expect(hook.result.current.submit('Write this')).resolves.toBe(false);
 await expect(hook.result.current.prepareHarnessTurn('turn')).rejects.toThrow('Open the current page');
 expect(bridge.capture).not.toHaveBeenCalled();
 expect(api.composeBuildProposal).not.toHaveBeenCalled();
});

it.each(['World','conversation','hidden'] as const)('discards delayed readonly proposal history after %s changes',async change=>{
 let finish!:(records:api.BuildProposalRecord[])=>void;
 vi.mocked(api.listBuildProposals).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 const hook=renderHook(({world,conversation,visible})=>useBuildCompose({worldId:world,pageDocumentId:null,
  history:{...history,world_id:world,conversation_id:conversation},bridge:null,enabled:false,readHistory:visible,onHistory:vi.fn()}),
  {initialProps:{world:'world',conversation:'conversation',visible:true}});
 await waitFor(()=>expect(api.listBuildProposals).toHaveBeenCalledTimes(1));
 hook.rerender({world:change==='World'?'other':'world',conversation:change==='conversation'?'other':'conversation',visible:change!=='hidden'});
 await act(async()=>{finish([receipt()]);});
 expect(hook.result.current.items).toHaveLength(0);
});

function withCompletedAuthoring(base:WorldAgentConversationHistoryResponse, record:api.BuildProposalRecord) {
 const provider='44444444-4444-4444-8444-444444444444', envelope='d'.repeat(64), receiptHash='e'.repeat(64);
 record.authorization={provider_attempt_id:provider,provider:'openai',model:'synthetic',api_mode:'responses',payload_sha256:envelope,
  payload_utf8_bytes:1,evidence_id:null,serializer_version:'openai-sdk-json-v1'};
 const completion={schema:'dmb_build_authoring_completion_v1',context_receipt_sha256:receiptHash,answer_basis:'prepared_page_proposal',
  answer_context_status:'proposal_ready',answer_segments:[{kind:'connective',text:'A preview is ready. Review it before inserting it into the page. Nothing has been saved or published.'}],
  citation_map:null,action_id:record.action_id,reservation_sha256:record.request_fingerprint,
  proposal_result_sha256:createHash('sha256').update(canonical(record.proposal)).digest('hex'),provider_attempt_id:provider,envelope_sha256:envelope};
 return {...base,turns:[{turn_id:'durable-turn',sequence:1,lifecycle_status:'completed',
  knowledge_context:{receipt:{context_receipt_sha256:receiptHash},completion}}]} as unknown as WorldAgentConversationHistoryResponse;
}
it('authorizes automatic placement only for the completed fresh turn and unchanged page',async()=>{
 let automaticAllowed=true;
 bridge.canAutomaticallyApply=()=>automaticAllowed;
 const blank={...captured,emptyPage:true as const,draftMarkdown:'\n'};
 vi.mocked(bridge.capture).mockResolvedValue(blank);
 vi.mocked(bridge.captureContext).mockResolvedValue({...await bridge.captureContext(),draft_markdown:'\n'});
 const clientTurn='33333333-3333-4333-8333-333333333333';
 const running={...history,turns:[{turn_id:'durable-turn',sequence:1,lifecycle_status:'running'}]} as WorldAgentConversationHistoryResponse;
 const hook=renderHook(({snapshot,sourceKey})=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:snapshot,bridge,enabled:true,onHistory:vi.fn(),sourceKey}),
  {initialProps:{snapshot:running,sourceKey:'page-1'}});
 let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn(clientTurn,false,false,false,undefined,true);});
 const request={...prepared!.capability!,instruction:'Write this page',origin:{client_turn_id:clientTurn,durable_turn_id:'durable-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'c'.repeat(64)}};
 const proposed=receipt(request);const completed=withCompletedAuthoring(running,proposed);
 vi.mocked(api.listBuildProposals).mockResolvedValue([proposed]);
 act(()=>hook.result.current.refresh());
 await waitFor(()=>expect(hook.result.current.pageElement).toBeTruthy());
 const control=()=>((hook.result.current.pageElement as unknown as {props:{automatic?:{current:()=>boolean;start:()=>boolean;recover:()=>boolean}}}).props.automatic);
 expect(control()).toBeUndefined();
 hook.rerender({snapshot:completed,sourceKey:'page-1'});
 await waitFor(()=>expect(control()).toBeDefined());
 const selected=control()!;expect(selected.current()).toBe(true);
 automaticAllowed=false;expect(selected.current()).toBe(false);expect(selected.start()).toBe(false);
 automaticAllowed=true;expect(selected.current()).toBe(true);
 const original=(completed.turns[0] as any).knowledge_context.completion;
 for(const patch of [{action_id:'55555555-5555-4555-8555-555555555555'}, {reservation_sha256:'f'.repeat(64)},
  {proposal_result_sha256:'f'.repeat(64)}, {schema:'dmb_build_intentional_response_completion_v1'}, null]) {
  const changed={...completed,turns:[{...completed.turns[0],knowledge_context:{receipt:{context_receipt_sha256:'e'.repeat(64)},completion:patch&&{...original,...patch}}}]} as unknown as WorldAgentConversationHistoryResponse;
  hook.rerender({snapshot:changed,sourceKey:'page-1'});expect(selected.current()).toBe(false);
 }
 hook.rerender({snapshot:completed,sourceKey:'page-1'});
 expect(control()!.start()).toBe(true);expect(control()!.start()).toBe(false);
 hook.rerender({snapshot:completed,sourceKey:'other-page-view'});
 expect(selected.current()).toBe(false);expect(selected.recover()).toBe(false);
});

it('keeps a blank-page proposal for review when the page requires an explicit save',async()=>{
 bridge.canAutomaticallyApply=()=>false;
 const blank={...captured,emptyPage:true as const,draftMarkdown:'\n'};
 vi.mocked(bridge.capture).mockResolvedValue(blank);
 vi.mocked(bridge.captureContext).mockResolvedValue({...await bridge.captureContext(),draft_markdown:'\n'});
 const clientTurn='33333333-3333-4333-8333-333333333333';
 const hook=renderHook(({snapshot})=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:snapshot,bridge,enabled:true,onHistory:vi.fn()}),
  {initialProps:{snapshot:history}});
 let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn(clientTurn,false,false,false,undefined,true);});
 const proposed=receipt({...prepared!.capability!,instruction:'Write this page',origin:{client_turn_id:clientTurn,
  durable_turn_id:'durable-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'c'.repeat(64)}});
 vi.mocked(api.listBuildProposals).mockResolvedValue([proposed]);
 act(()=>hook.result.current.refresh());
 hook.rerender({snapshot:withCompletedAuthoring(history,proposed)});
 await waitFor(()=>expect(hook.result.current.pageElement).toBeTruthy());
 expect((hook.result.current.pageElement as unknown as {props:{automatic?:unknown}}).props.automatic).toBeUndefined();
});

it('never grants automatic placement to an old or unrelated proposal',async()=>{
 const old=receipt();old.reservation.origin={client_turn_id:'older',durable_turn_id:'durable-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'c'.repeat(64)};
 vi.mocked(api.listBuildProposals).mockResolvedValue([old]);
 const completed={...history,turns:[{turn_id:'durable-turn',sequence:1,lifecycle_status:'completed'}]} as WorldAgentConversationHistoryResponse;
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:completed,bridge,enabled:true,onHistory:vi.fn()}));
 await waitFor(()=>expect(hook.result.current.pageElement).toBeTruthy());
 expect((hook.result.current.pageElement as unknown as {props:{automatic?:unknown}}).props.automatic).toBeUndefined();
});

it('invalidates an earlier provisional action when another Send begins',async()=>{
 const blank={...captured,emptyPage:true as const,draftMarkdown:'\n'};
 vi.mocked(bridge.capture).mockResolvedValue(blank);
 vi.mocked(bridge.captureContext).mockResolvedValue({...await bridge.captureContext(),draft_markdown:'\n'});
 const clientTurn='33333333-3333-4333-8333-333333333333';
 const running={...history,turns:[{turn_id:'durable-turn',sequence:1,lifecycle_status:'running'}]} as WorldAgentConversationHistoryResponse;
 const hook=renderHook(({snapshot})=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:snapshot,bridge,enabled:true,onHistory:vi.fn()}),{initialProps:{snapshot:running}});
 let first:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{first=await hook.result.current.prepareHarnessTurn(clientTurn,false,false,false,undefined,true);});
 const old=receipt({...first!.capability!,instruction:'Write this page',origin:{client_turn_id:clientTurn,durable_turn_id:'durable-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'c'.repeat(64)}});
 const completed=withCompletedAuthoring(running,old);
 vi.mocked(api.listBuildProposals).mockResolvedValue([old]);act(()=>hook.result.current.refresh());
 await waitFor(()=>expect(hook.result.current.pageElement).toBeTruthy());
 hook.rerender({snapshot:completed});
 await waitFor(()=>expect((hook.result.current.pageElement as any).props.automatic).toBeDefined());
 const oldControl=(hook.result.current.pageElement as unknown as {props:{automatic:{current:()=>boolean}}}).props.automatic;
 expect(oldControl.current()).toBe(true);
 await act(async()=>{await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333334',true);});
 expect(oldControl.current()).toBe(false);
});

it('places the completed fresh Send into the real blank editor without another click',async()=>{
 const {Editor}=await import('@tiptap/core');
 const {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS}=await import('../../tiptap/MarkdownEditorCore');
 const {PAGE_COMPOSER_EXTENSIONS}=await import('../../tiptap/pageComposer/PageRow');
 const {createBuildComposeBridge}=await import('../../buildSurface/buildComposeBridge');
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:'<p></p>'});
 const persist=vi.fn(async()=>undefined);let pending=Promise.resolve();
 Object.defineProperty(navigator,'locks',{configurable:true,value:{request:vi.fn((_name:string,work:()=>Promise<unknown>)=>{
  const result=pending.then(work);pending=result.then(()=>undefined,()=>undefined);return result;
 })}});
 Object.defineProperty(globalThis,'crypto',{value:webcrypto,configurable:true});sessionStorage.clear();
 const actual=createBuildComposeBridge(()=>({editor,worldId:'world',documentId:'doc',revision:1,
  contentSha256:'a'.repeat(64),visibility:'internal',draftGeneration:0,selectionGeneration:0,
  canEdit:true,pagePresentation:null,savedMarkdown:''}),vi.fn(),persist);
 const clientTurn='33333333-3333-4333-8333-333333333333';
 let stored:import('../../api/buildProposalReviewApi').BuildProposalReview|undefined;
 vi.mocked(proposalReview).mockImplementation(async(_world,action,command)=>{
  if(!stored)throw new Error('Missing synthetic review');
  if(command?.operation==='prepare')stored={...stored,revision:stored.revision+1,state:'applying',apply:{placement_caret:stored.placement_caret,
   apply_id:command.apply_id!,before_editor_sha256:blankRecord!.reservation.basis.editor_sha256!,before_draft_sha256:blankRecord!.reservation.basis.draft_sha256,
   after_editor_sha256:command.after_editor_sha256!,after_draft_sha256:command.after_draft_sha256!,reviewed_sha256:stored.markdown_sha256}};
  if(command?.operation==='save')stored={...stored,revision:stored.revision+1,markdown:command.markdown!,markdown_sha256:createHash('sha256').update(command.markdown!).digest('hex')};
  if(command?.operation==='confirm')stored={...stored,revision:stored.revision+1,state:'applied'};
  expect(action).toBe(blankRecord!.action_id);return structuredClone(stored);
 });
 let blankRecord:api.BuildProposalRecord|undefined;
 function Harness(){
  const [snapshot,setSnapshot]=useState(history);
  const compose=useBuildCompose({worldId:'world',pageDocumentId:'doc',history:snapshot,bridge:actual,enabled:true,onHistory:setSnapshot});
  async function send(){
   const prepared=await compose.prepareHarnessTurn(clientTurn,false,false,false,undefined,true);
   const request={...prepared.capability!,instruction:'Write this page',origin:{client_turn_id:clientTurn,durable_turn_id:'durable-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'c'.repeat(64)}};
   blankRecord=receipt(request);const completed=withCompletedAuthoring(history,blankRecord);
   stored={schema:'dmb_build_proposal_review_v2',world_id:'world',action_id:blankRecord.action_id,reservation_sha256:blankRecord.request_fingerprint,
    placement_caret:request.basis.caret,revision:1,state:'editing',markdown:blankRecord.proposal!.replacement_markdown,
    markdown_sha256:createHash('sha256').update(blankRecord.proposal!.replacement_markdown).digest('hex'),apply:null,updated_at:''};
   vi.mocked(api.listBuildProposals).mockResolvedValue([blankRecord]);setSnapshot(completed);compose.refresh();
  }
  return <><button onClick={()=>{void send();}}>Send</button>{compose.pageElement}</>;
 }
 try{
  render(<Harness/>);fireEvent.click(screen.getByRole('button',{name:'Send'}));
  await waitFor(()=>expect(stored?.state).toBe('applied'));
  expect(editor.getText()).toContain('Nella');expect(persist).toHaveBeenCalledTimes(1);
  expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(1);
 } finally {editor.destroy();}
});

it.each([false,true])('fresh Send preserves an older review when edited=%s',async edited=>{
 const blank={...captured,emptyPage:true as const,draftMarkdown:'\n'};
 vi.mocked(bridge.capture).mockResolvedValue(blank);
 vi.mocked(bridge.captureContext).mockResolvedValue({...await bridge.captureContext(),draft_markdown:'\n'});
 const old=receipt();old.created_at='2026-01-01';
 vi.mocked(api.listBuildProposals).mockResolvedValue([old]);
 vi.mocked(proposalReview).mockResolvedValue({schema:'dmb_build_proposal_review_v2',world_id:'world',action_id:old.action_id,
  reservation_sha256:old.request_fingerprint,placement_caret:1,revision:1,state:'editing',markdown:old.proposal!.replacement_markdown,
  markdown_sha256:'d'.repeat(64),apply:null,updated_at:''});
 const running={...history,turns:[{turn_id:'durable-turn',sequence:1,lifecycle_status:'running'}]} as WorldAgentConversationHistoryResponse;
 const hook=renderHook(({snapshot})=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:snapshot,bridge,enabled:true,onHistory:vi.fn()}),{initialProps:{snapshot:running}});
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));
 const view=render(<>{hook.result.current.items.map(item=><Fragment key={item.key}>{item.element}</Fragment>)}</>);
 fireEvent.click(screen.getByRole('button',{name:'Review suggestion on page'}));
 if(edited)sessionStorage.setItem(`dmb:proposal-review-draft:v1:world:${old.action_id}`,'retained edited text');
 const clientTurn='33333333-3333-4333-8333-333333333333';let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn(clientTurn,false,false,false,undefined,true);});
 expect((hook.result.current.pageElement as unknown as {props:{record:api.BuildProposalRecord}}).props.record.action_id).toBe(old.action_id);
 const next=receipt({...prepared!.capability!,instruction:'Write this page',origin:{client_turn_id:clientTurn,durable_turn_id:'durable-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'c'.repeat(64)}});
 next.created_at='2026-02-01';const completed=withCompletedAuthoring(running,next);
 vi.mocked(api.listBuildProposals).mockResolvedValue([old,next]);act(()=>hook.result.current.refresh());
 hook.rerender({snapshot:completed});
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(2));
 const props=()=>((hook.result.current.pageElement as unknown as {props:{record:api.BuildProposalRecord;automatic?:unknown}}).props);
 if(edited){expect(props().record.action_id).toBe(old.action_id);expect(props().automatic).toBeUndefined();
  expect(sessionStorage.getItem(`dmb:proposal-review-draft:v1:world:${old.action_id}`)).toBe('retained edited text');}
 else {await waitFor(()=>expect(props().automatic).toBeDefined());expect(props().record.action_id).toBe(next.action_id);}
 view.unmount();
});

it('does not block a new Send on an unavailable older review lookup',async()=>{
 const blank={...captured,emptyPage:true as const,draftMarkdown:'\n'};
 vi.mocked(bridge.capture).mockResolvedValue(blank);
 vi.mocked(bridge.captureContext).mockResolvedValue({...await bridge.captureContext(),draft_markdown:'\n'});
 const old=receipt();vi.mocked(api.listBuildProposals).mockResolvedValue([old]);
 vi.mocked(proposalReview).mockImplementation(()=>new Promise(()=>{}));
 const hook=renderHook(()=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history,bridge,enabled:true,onHistory:vi.fn()}));
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));
 const view=render(<>{hook.result.current.items.map(item=><Fragment key={item.key}>{item.element}</Fragment>)}</>);
 fireEvent.click(screen.getByRole('button',{name:'Review suggestion on page'}));
 let result:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{result=await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333333',false,false,false,undefined,true);});
 expect(result?.capability).toBeDefined();expect(proposalReview).not.toHaveBeenCalled();
 expect((hook.result.current.pageElement as unknown as {props:{record:api.BuildProposalRecord}}).props.record.action_id).toBe(old.action_id);
 view.unmount();
});

it.each(['busy','applying','edit-during-check','new-send','equivalent-history','equivalent-proposal'])('handles older review handoff: %s',async scenario=>{
 const blank={...captured,emptyPage:true as const,draftMarkdown:'\n'};
 vi.mocked(bridge.capture).mockResolvedValue(blank);
 vi.mocked(bridge.captureContext).mockResolvedValue({...await bridge.captureContext(),draft_markdown:'\n'});
 const old=receipt();old.created_at='2026-01-01';vi.mocked(api.listBuildProposals).mockResolvedValue([old]);
 const prior={schema:'dmb_build_proposal_review_v2' as const,world_id:'world',action_id:old.action_id,reservation_sha256:old.request_fingerprint,
  placement_caret:old.reservation.basis.caret,revision:1,state:'editing' as const,markdown:old.proposal!.replacement_markdown,
  markdown_sha256:'d'.repeat(64),apply:null,updated_at:''};
 let release!: (value:typeof prior)=>void;
 if(scenario==='busy')Object.defineProperty(navigator,'locks',{configurable:true,value:{request:vi.fn((_name:string,_options:unknown,work:(lock:null)=>unknown)=>work(null))}});
 else if(scenario==='applying')vi.mocked(proposalReview).mockResolvedValue({...prior,state:'applying'});
 else vi.mocked(proposalReview).mockImplementation(()=>new Promise(resolve=>{release=resolve;}));
 const running={...history,turns:[{turn_id:'durable-turn',sequence:1,lifecycle_status:'running'}]} as WorldAgentConversationHistoryResponse;
 const hook=renderHook(({snapshot})=>useBuildCompose({worldId:'world',pageDocumentId:'doc',history:snapshot,bridge,enabled:true,onHistory:vi.fn()}),{initialProps:{snapshot:running}});
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(1));
 const view=render(<>{hook.result.current.items.map(item=><Fragment key={item.key}>{item.element}</Fragment>)}</>);
 fireEvent.click(screen.getByRole('button',{name:'Review suggestion on page'}));
 const clientTurn='33333333-3333-4333-8333-333333333333';let prepared:Awaited<ReturnType<typeof hook.result.current.prepareHarnessTurn>>|undefined;
 await act(async()=>{prepared=await hook.result.current.prepareHarnessTurn(clientTurn,false,false,false,undefined,true);});
 const next=receipt({...prepared!.capability!,instruction:'Write this page',origin:{client_turn_id:clientTurn,durable_turn_id:'durable-turn',turn_attempt:1,broker_operation_id:'operation',arguments_sha256:'c'.repeat(64)}});
 next.created_at='2026-02-01';old.created_at='2026-01-01';const completed=withCompletedAuthoring(running,next);
 vi.mocked(api.listBuildProposals).mockResolvedValue([old,next]);act(()=>hook.result.current.refresh());hook.rerender({snapshot:completed});
 await waitFor(()=>expect(hook.result.current.items).toHaveLength(2));
 if(scenario==='busy')await waitFor(()=>expect(navigator.locks.request).toHaveBeenCalled());
 else await waitFor(()=>expect(proposalReview).toHaveBeenCalled());
 if(scenario==='edit-during-check'){
  const props=(hook.result.current.pageElement as unknown as {props:{onLocalEdit:()=>void}}).props;
  act(()=>props.onLocalEdit());await act(async()=>{release(prior);});
 } else if(scenario==='equivalent-proposal'){
  vi.mocked(api.listBuildProposals).mockResolvedValue([old,JSON.parse(JSON.stringify(next))]);
  act(()=>hook.result.current.refresh());
  await waitFor(()=>expect(api.listBuildProposals).toHaveBeenCalledTimes(3));
  await act(async()=>{release(prior);});
 } else if(scenario==='equivalent-history'){
  hook.rerender({snapshot:{...completed,turns:completed.turns.map(turn=>({...turn}))}});
  await act(async()=>{release(prior);});
 } else if(scenario==='new-send'){
  await act(async()=>{await hook.result.current.prepareHarnessTurn('33333333-3333-4333-8333-333333333334',true);});
  await act(async()=>{release(prior);});
 }
 await act(async()=>{await Promise.resolve();});
 if(scenario==='equivalent-history'||scenario==='equivalent-proposal'){
  await waitFor(()=>expect((hook.result.current.pageElement as unknown as {props:{record:api.BuildProposalRecord}}).props.record.action_id).toBe(next.action_id));
 }else{
  expect((hook.result.current.pageElement as unknown as {props:{record:api.BuildProposalRecord}}).props.record.action_id).toBe(old.action_id);
  if(scenario!=='new-send'){
   view.rerender(<>{hook.result.current.items.map(item=><Fragment key={item.key}>{item.element}</Fragment>)}</>);
   expect(screen.getByRole('status')).toHaveTextContent('Finish reviewing the earlier suggestion to add this one.');
  }
 }
 view.unmount();
});
