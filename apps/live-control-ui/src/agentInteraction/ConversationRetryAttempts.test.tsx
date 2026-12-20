import type { LibraryTurns } from '../api/conversationLibraryApi';
import {act,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {it,expect,vi,beforeEach} from 'vitest';
import {ConversationRetryAttempts} from './ConversationRetryAttempts';
import {readRetryAttempts,type TurnRetryContext} from '../api/conversationRetryApi';
vi.mock('../api/conversationRetryApi',()=>({readRetryAttempts:vi.fn()}));
import {BuddyTurnInspection} from '../planSurface/components/BuddyTurnInspection';
import {getWorldAgentTurnContextTrace} from '../api/liveApi';
vi.mock('../api/liveApi',async importOriginal=>({...await importOriginal<typeof import('../api/liveApi')>(),getWorldAgentTurnContextTrace:vi.fn()}));
const context={world_id:'world',conversation_id:'conversation',turn_id:'leaf',root_id:'root',ordinal:2,revision:4,predecessor_id:'prior',successor_id:null,eligible:false,reason:'not_terminal'} as TurnRetryContext;
const page=(id:string,n:number,next:number|null)=>({schema:'dmb_conversation_library_turns_v3' as const,world_id:'world',conversation_id:'conversation',turns:[{turn_id:id,sequence:n+1,status:'interrupted',user_text:'question',assistant_text:null,reply_object:null,retry_context:{...context,turn_id:id,ordinal:n,predecessor_id:n===0?null:"root",successor_id:n===0?"prior":"leaf",reason:"retried" as const}}],next_before_sequence:next});
const complete=()=>({...page('root',0,null),turns:[...page('root',0,null).turns,...page('prior',1,null).turns]});
beforeEach(()=>vi.resetAllMocks());
it('loads bounded previous attempts only on expansion, then deliberate pagination',async()=>{
 vi.mocked(readRetryAttempts).mockResolvedValueOnce(page('prior',1,2)).mockResolvedValueOnce(page('root',0,null));
 render(<ConversationRetryAttempts context={context}/>);expect(readRetryAttempts).not.toHaveBeenCalled();
 const details=screen.getByText('Previous attempts · 2').closest('details')!;details.open=true;fireEvent(details,new Event('toggle'));
 await screen.findByText('Attempt 2 · interrupted');expect(readRetryAttempts).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole('button',{name:'Earlier attempts'}));await screen.findByText('Attempt 1 · interrupted');
 expect(readRetryAttempts).toHaveBeenLastCalledWith('world','conversation','leaf',2,expect.any(AbortSignal));expect(screen.queryByRole('button',{name:'Retry question'})).not.toBeInTheDocument();
});
it.each(['missing','skipped','wrong successor','wrong predecessor','truncated','wrong boundary'])('rejects %s history links',async kind=>{
 const value=complete();
 if(kind==='missing') value.turns=[];
 if(kind==='skipped') value.turns.pop();
 if(kind==='wrong successor') value.turns[1].retry_context.successor_id='different';
 if(kind==='wrong predecessor') value.turns[1].retry_context.predecessor_id='different';
 if(kind==='truncated') value.turns.shift();
 if(kind==='wrong boundary') value.turns[1].turn_id=value.turns[1].retry_context.turn_id='sibling';
 vi.mocked(readRetryAttempts).mockResolvedValueOnce(value);
 render(<ConversationRetryAttempts context={context}/>);
 fireEvent.click(screen.getByText('Previous attempts · 2'));
 expect(await screen.findByRole('alert')).toHaveTextContent('couldn’t load previous attempts');
 expect(screen.queryByText(/Attempt [12] ·/)).toBeNull();
});

it('reloads just the older page after a broken link and retains the newer attempt',async()=>{
 const broken=page('root',0,null);
 broken.turns[0].retry_context.successor_id='sibling';
 vi.mocked(readRetryAttempts).mockResolvedValueOnce(page('prior',1,2))
   .mockResolvedValueOnce(broken).mockResolvedValueOnce(page('root',0,null));
 render(<ConversationRetryAttempts context={context}/>);
 fireEvent.click(screen.getByText('Previous attempts · 2'));
 await screen.findByText('Attempt 2 · interrupted');
 fireEvent.click(screen.getByRole('button',{name:'Earlier attempts'}));
 fireEvent.click(await screen.findByRole('button',{name:'Reload previous attempts'}));
 expect(screen.getByText('Attempt 2 · interrupted')).toBeVisible();
 await screen.findByText('Attempt 1 · interrupted');
 expect(vi.mocked(readRetryAttempts).mock.calls.map(call=>call[3])).toEqual([undefined,2,2]);
 expect(screen.getAllByText('Attempt 2 · interrupted')).toHaveLength(1);
});

it('rejects foreign chain content',async()=>{
 const value=page('bad',0,null);value.turns[0].retry_context.root_id='foreign';
 vi.mocked(readRetryAttempts).mockResolvedValueOnce(value);render(<ConversationRetryAttempts context={context}/>);
 const details=screen.getByText('Previous attempts · 2').closest('details')!;details.open=true;fireEvent(details,new Event('toggle'));
 expect(await screen.findByRole('alert')).toHaveTextContent('couldn’t load previous attempts');expect(screen.queryByText('Attempt 1 · interrupted')).not.toBeInTheDocument();
});

it('keeps private transport details out of the alert and retries only the read',async()=>{
 vi.mocked(readRetryAttempts).mockRejectedValueOnce(new Error('PRIVATE DETAIL')).mockResolvedValueOnce(complete());
 render(<ConversationRetryAttempts context={context}/>);
 fireEvent.click(screen.getByText('Previous attempts · 2'));
 expect(await screen.findByRole('alert')).toHaveTextContent('couldn’t load previous attempts');
 expect(screen.queryByText(/PRIVATE DETAIL/)).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:'Reload previous attempts'}));
 await screen.findByText('Attempt 1 · interrupted');
 expect(readRetryAttempts).toHaveBeenCalledTimes(2);
 expect(screen.queryByRole('alert')).toBeNull();
});

function traceResponse(conversation='conversation'){
 return {schema:'dmb_agent_turn_context_trace_response_v1' as const,world_id:'world',turn_id:'root',attempts:[{
  schema:'dmb_turn_context_trace_v1' as const,trace_id:'captured-root',world_id:'world',conversation_id:conversation,turn_id:'root',
  attempt:1,execution_start_sequence:0,started_at:'2026-10-25T00:00:00Z',closed_at:'2026-10-25T00:00:01Z',
  terminal_status:'interrupted' as const,capture_status:'complete' as const,capture_failure_code:null,observations:[],
 }]};
}
it.each([true,false])('reads an ancestor trace with its own inspection owner (nested in current turn: %s)',async nested=>{
 vi.mocked(readRetryAttempts).mockResolvedValue(complete());
 vi.mocked(getWorldAgentTurnContextTrace).mockResolvedValue(traceResponse());
 const child=<ConversationRetryAttempts context={context}/>;
 render(nested?<BuddyTurnInspection worldId="world" conversationId="conversation" turnId="leaf" lifecycle="completed">{child}</BuddyTurnInspection>:child);
 const attempts=screen.getByText('Previous attempts · 2').closest('details')!;attempts.open=true;fireEvent(attempts,new Event('toggle'));
 await screen.findByText('Attempt 1 · interrupted');expect(getWorldAgentTurnContextTrace).not.toHaveBeenCalled();
 const trace=screen.getAllByText('Trace')[0].closest('details')!;trace.open=true;fireEvent(trace,new Event('toggle'));
 await screen.findByText('Reply error report');
 expect(getWorldAgentTurnContextTrace).toHaveBeenCalledExactlyOnceWith('world','root',expect.any(AbortSignal));
 expect(screen.queryByText('Trace does not match this conversation turn.')).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Retry question'})).not.toBeInTheDocument();
});
it('stops a pending trace when the GM closes previous attempts',async()=>{
 vi.mocked(readRetryAttempts).mockResolvedValueOnce(complete());
 vi.mocked(getWorldAgentTurnContextTrace).mockImplementationOnce(()=>new Promise(()=>{}));
 render(<ConversationRetryAttempts context={context}/>);
 const summary=screen.getByText('Previous attempts · 2');
 fireEvent.click(summary);
 fireEvent.click((await screen.findAllByText('Trace'))[0]);
 await waitFor(()=>expect(getWorldAgentTurnContextTrace).toHaveBeenCalledTimes(1));
 const signal=vi.mocked(getWorldAgentTurnContextTrace).mock.calls[0][2]!;
 expect(signal.aborted).toBe(false);
 fireEvent.click(summary);
 await waitFor(()=>expect(signal.aborted).toBe(true));
 fireEvent.click(summary);
 await screen.findAllByText('Trace');
 expect(readRetryAttempts).toHaveBeenCalledTimes(1);
 expect(getWorldAgentTurnContextTrace).toHaveBeenCalledTimes(1);
});

it('still rejects a foreign ancestor trace response',async()=>{
 vi.mocked(readRetryAttempts).mockResolvedValue(complete());
 vi.mocked(getWorldAgentTurnContextTrace).mockResolvedValue(traceResponse('foreign'));
 render(<ConversationRetryAttempts context={context}/>);
 const attempts=screen.getByText('Previous attempts · 2').closest('details')!;attempts.open=true;fireEvent(attempts,new Event('toggle'));
 await screen.findByText('Attempt 1 · interrupted');
 const trace=screen.getAllByText('Trace')[0].closest('details')!;trace.open=true;fireEvent(trace,new Event('toggle'));
 expect(await screen.findByRole('alert')).toHaveTextContent('Execution trace is unavailable');
 expect(screen.queryByText('How Buddy built this reply')).not.toBeInTheDocument();
});

it('keeps the current request loading when an earlier request for the same turn resolves', async () => {
  const context: TurnRetryContext = {
    world_id: 'world', conversation_id: 'conversation', turn_id: 'A', root_id: 'root',
    revision: 1, ordinal: 1, predecessor_id: 'previous', successor_id: null,
    eligible: false, reason: 'retried',
  };
  const pending: { signal: AbortSignal; resolve: (page: LibraryTurns) => void }[] = [];
  vi.mocked(readRetryAttempts).mockImplementation((_world, _conversation, _turn, _before, signal) =>
    new Promise(resolve => pending.push({ signal: signal!, resolve })));
  const { container, rerender, unmount } = render(<ConversationRetryAttempts context={context} />);
  const panel = container.querySelector('details')!;
  const open = () => {
    panel.open = true;
    fireEvent(panel, new Event('toggle'));
  };

  open();
  rerender(<ConversationRetryAttempts context={{ ...context, turn_id: 'B' }} />);
  open();
  rerender(<ConversationRetryAttempts context={context} />);
  open();
  expect(pending.map(request => request.signal.aborted)).toEqual([true, true, false]);

  await act(async () => pending[0].resolve({
    schema: 'dmb_conversation_library_turns_v3', world_id: 'world',
    conversation_id: 'conversation', turns: [], next_before_sequence: null,
  }));
  expect(screen.getByText('Loading previous attempts…')).toBeVisible();
  unmount();
  expect(pending[2].signal.aborted).toBe(true);
});
