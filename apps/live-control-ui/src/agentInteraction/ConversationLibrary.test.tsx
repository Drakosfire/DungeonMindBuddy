import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,beforeAll,beforeEach,expect,it,vi} from 'vitest';
import * as attempts from './conversationAttemptGroups';
import {ConversationLibrary} from './ConversationLibrary';
import {LiveApiError} from '../api/liveApi';
import * as api from '../api/conversationLibraryApi';
import {runBulkConversationLifecycle,type BulkConversationPlan} from './conversationBulkLifecycle';
vi.mock('../api/conversationLibraryApi',()=>({creativeChoices:vi.fn(),listConversations:vi.fn(),readConversationName:vi.fn(),readConversationTurns:vi.fn(),readConversationMessages:vi.fn(),renameConversation:vi.fn()}));
vi.mock('../planSurface/components/BuddyContextTraceLoader',()=>({BuddyContextTraceLoader:()=> <p>Explicit trace</p>}));
const current='11111111-1111-4111-8111-111111111111',old='22222222-2222-4222-8222-222222222222';
const meta=(id=current,world='world-one')=>({conversation_id:id,world_id:world,title:id===current?'Current piece':'Archived piece',name_revision:0,status:id===current?'active' as const:'archived' as const,turn_count:1,created_at:'2026-10-24T12:00:00Z',updated_at:'2026-10-24T12:00:00Z'});
const page=(id=current,world='world-one')=>({schema:'dmb_conversation_library_turns_v3' as const,world_id:world,conversation_id:id,turns:[{turn_id:'33333333-3333-4333-8333-333333333333',sequence:1,status:'completed',user_text:id===current?'Current question':'Archived question',assistant_text:'Saved reply',reply_object:null,retry_context:null}],next_before_sequence:null});
const messages=(id=current,world='world-one')=>({schema:'dmb_conversation_messages_v1' as const,world_id:world,conversation_id:id,messages:page(id,world).turns.map(({turn_id,sequence,status,user_text,assistant_text})=>({turn_id,sequence,status,user_text,assistant_text})),next_before_sequence:null as number|null});
beforeAll(()=>{
 Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value(this:HTMLDialogElement){this.setAttribute('open','');}});
 Object.defineProperty(HTMLDialogElement.prototype,'close',{configurable:true,value(this:HTMLDialogElement){this.removeAttribute('open');}});
});
beforeEach(()=>{vi.clearAllMocks();vi.mocked(api.listConversations).mockImplementation(async(world,status)=>({schema:'dmb_conversation_library_v1',world_id:world,status,items:[meta(current,world),meta(old,world)],next_before:null}));vi.mocked(api.readConversationName).mockImplementation(async(world,id)=>meta(id,world));vi.mocked(api.readConversationTurns).mockImplementation(async(world,id)=>page(id,world));vi.mocked(api.readConversationMessages).mockImplementation(async(world,id)=>messages(id,world));});
afterEach(()=>cleanup());
it("keeps private failures out of the library and logs while allowing a retry",async()=>{
 const warn=vi.spyOn(console,"warn").mockImplementation(()=>{});
 try {
  vi.mocked(api.listConversations).mockRejectedValueOnce(new LiveApiError("private draft bytes",503));
  render(<><textarea aria-label="Current composer" defaultValue="Unsent work"/><ConversationLibrary worldId="world-one" onClose={()=>{}}/></>);
  expect(await screen.findByRole("alert")).toHaveTextContent("couldn’t load the conversation list");
  expect(screen.queryByText(/private draft bytes/)).toBeNull();
  expect(warn).toHaveBeenCalledWith("Conversation library operation failed",{action:"list",status:503});
  expect(JSON.stringify(warn.mock.calls)).not.toContain("private draft bytes");
  fireEvent.click(screen.getByRole("button",{name:"Retry list"}));
  await screen.findByText("Current question");
  vi.mocked(api.readConversationMessages).mockRejectedValueOnce(new Error("private server response"));
  fireEvent.click(screen.getByRole("button",{name:/Archived piece/}));
  expect(await screen.findByRole("alert")).toHaveTextContent("couldn’t open this conversation");
  expect(screen.queryByText(/private server response/)).toBeNull();
  expect(screen.getByLabelText("Current composer")).toHaveValue("Unsent work");
 } finally { warn.mockRestore(); }
});

it('reads and names archived work without touching the current composer',async()=>{
 render(<><textarea aria-label="Current composer" defaultValue="Unsent work"/><ConversationLibrary worldId="world-one" onClose={()=>{}}/></>);
 await screen.findByText('Current question');fireEvent.click(screen.getByRole('button',{name:/Archived piece/}));await screen.findByText('Archived question');
 fireEvent.click(screen.getByText('•••'));
 expect(screen.getByRole('button',{name:'Export conversation',exact:true})).toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Export with diagnostics'})).toBeInTheDocument();
 expect(screen.getByLabelText('Current composer')).toHaveValue('Unsent work');
 fireEvent.click(screen.getByRole('button',{name:'Rename conversation'}));
 fireEvent.change(screen.getByLabelText('Conversation name'),{target:{value:'Shop relationships'}});
 vi.mocked(api.renameConversation).mockResolvedValue({...meta(old),title:'Shop relationships',name_revision:1});
 fireEvent.click(screen.getByRole('button',{name:'Save name'}));await screen.findByText('Name saved.');expect(api.renameConversation).toHaveBeenCalledWith('world-one',old,'Shop relationships',0);
});
it('keeps an uncertain typed name and retries its exact revision',async()=>{
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);await screen.findByText('Current question');fireEvent.click(screen.getByText('•••'));fireEvent.click(screen.getByRole('button',{name:'Rename conversation'}));fireEvent.change(screen.getByLabelText('Conversation name'),{target:{value:'Keep name'}});
 vi.mocked(api.renameConversation).mockRejectedValueOnce(new Error('Connection lost')).mockResolvedValueOnce({...meta(),title:'Keep name',name_revision:1});
 fireEvent.click(screen.getByRole('button',{name:'Save name'}));
 expect(await screen.findByRole('alert')).toHaveTextContent("couldn’t confirm the name change");
 expect(screen.queryByText(/Connection lost/)).toBeNull();expect(screen.getByLabelText('Conversation name')).toHaveValue('Keep name');
 fireEvent.click(screen.getByRole('button',{name:'Save name'}));await screen.findByText('Name saved.');expect(vi.mocked(api.renameConversation).mock.calls).toEqual([['world-one',current,'Keep name',0],['world-one',current,'Keep name',0]]);
});
it('reuses the initial list summary and refreshes an explicitly selected row',async()=>{
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 expect(api.readConversationName).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:/Archived piece/}));
 await screen.findByText('Archived question');
 expect(api.readConversationName).toHaveBeenCalledExactlyOnceWith('world-one',old,expect.any(AbortSignal));
});
it('ignores departed World reads even after A B A',async()=>{
 let finish!:(v:api.ConversationSummary)=>void;vi.mocked(api.readConversationName).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 const view=render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);await screen.findByText('Current question');fireEvent.click(screen.getByRole('button',{name:/Archived piece/}));await waitFor(()=>expect(api.readConversationName).toHaveBeenCalled());
 view.rerender(<ConversationLibrary worldId="world-two" onClose={()=>{}}/>);await screen.findByText('Current question');view.rerender(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);await screen.findByText('Current question');
 await act(async()=>{finish({...meta(),title:'STALE NAME'});});expect(screen.queryByDisplayValue('STALE NAME')).not.toBeInTheDocument();expect(screen.queryByText('STALE NAME')).not.toBeInTheDocument();
});
it('ignores a late transcript after another selection',async()=>{
 let finish!:(v:api.ConversationMessages)=>void;vi.mocked(api.readConversationMessages).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);fireEvent.click(await screen.findByRole('button',{name:/Archived piece/}));await screen.findByText('Archived question');
 await act(async()=>{finish(messages());});expect(screen.queryByText('Current question')).not.toBeInTheDocument();
});
it('loads earlier turns and traces only on request',async()=>{
 vi.mocked(api.readConversationMessages).mockResolvedValueOnce({...messages(),messages:[{...messages().messages[0],sequence:51}],next_before_sequence:51}).mockResolvedValueOnce({...messages(),messages:[{...messages().messages[0],turn_id:'44444444-4444-4444-8444-444444444444',user_text:'Earlier question'}]});
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);fireEvent.click(await screen.findByRole('button',{name:'Earlier messages'}));await screen.findByText('Earlier question');expect(api.readConversationMessages).toHaveBeenLastCalledWith('world-one',current,51,expect.any(AbortSignal));
 expect(screen.queryByText('Explicit trace')).not.toBeInTheDocument();fireEvent.click(screen.getByRole('button',{name:'Load saved details'}));await screen.findByText('Full saved details');fireEvent.click(screen.getAllByText('Trace')[0]);await screen.findByText('Explicit trace');
});

it('shows saved object-only questions and page object links without editable chat plans',async()=>{
 const source={world_id:'world-one',conversation_id:current,turn_id:page().turns[0].turn_id,document_id:'source page',surface_id:'build' as const};
 vi.mocked(api.readConversationTurns).mockResolvedValue({...page(),turns:[
  {...page().turns[0],assistant_text:'',reply_object:{kind:'questions',source,questions:[{text:'Which shop should we develop?'}]}},
  {...page().turns[0],turn_id:old,sequence:2,user_text:'Prepare a plan',assistant_text:'Held for review.',reply_object:{kind:'page_object',object_kind:'plan',source:{...source,turn_id:old}}},
 ]});
 render(<><textarea aria-label="Current composer" defaultValue="Newer unsent note"/><ConversationLibrary worldId="world-one" onClose={()=>{}}/></>);
 await screen.findByRole('button',{name:'Load saved details'});expect(api.readConversationTurns).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Load saved details'}));
 expect(await screen.findByRole('region',{name:'Saved clarifying questions'})).toHaveTextContent('Which shop should we develop?');
 expect(screen.queryByText('No saved reply.')).not.toBeInTheDocument();
 expect(screen.getByRole('link',{name:'Open source page'})).toHaveAttribute('href','/build?world=world-one&documentId=source+page');
 expect(screen.getByText('Held for review.')).toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Continue step'})).not.toBeInTheDocument();
 expect(screen.getByLabelText('Current composer')).toHaveValue('Newer unsent note');
});


it('previews without switching and explicitly continues with the existing pointer command',async()=>{
 const onContinue=vi.fn().mockResolvedValue(undefined);
 render(<><textarea aria-label="Unsent draft" defaultValue="Keep my idea"/><ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onContinue={onContinue}/></>);
 await screen.findByText('Current question');fireEvent.click(screen.getByRole('button',{name:/Archived piece/}));await screen.findByText('Archived question');
 expect(onContinue).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Continue conversation',exact:true}));
 await waitFor(()=>expect(onContinue).toHaveBeenCalledTimes(1));expect(onContinue.mock.calls[0][0]).toMatchObject({world_id:'world-one',conversation_id:old,expected_pointer_revision:8,expected_active_conversation_id:current});
 expect(screen.getByLabelText('Unsent draft')).toHaveValue('Keep my idea');
});
it('retries an uncertain switch with the same command identity and blocks unavailable switching',async()=>{
 const onContinue=vi.fn().mockRejectedValueOnce(new Error('Connection lost')).mockResolvedValue(undefined);
 const view=render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onContinue={onContinue} continueDisabledReason="Reply in progress"/>);
 fireEvent.click(await screen.findByRole('button',{name:/Archived piece/}));await screen.findByText('Archived question');expect(screen.getByRole('button',{name:'Continue conversation',exact:true})).toBeDisabled();
 view.rerender(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onContinue={onContinue}/>);
 fireEvent.click(screen.getByRole('button',{name:'Continue conversation',exact:true}));await screen.findByRole('alert');
 fireEvent.click(screen.getByRole('button',{name:'Continue conversation',exact:true}));await waitFor(()=>expect(onContinue).toHaveBeenCalledTimes(2));expect(onContinue.mock.calls[1][0]).toEqual(onContinue.mock.calls[0][0]);
});

it('rebases a definitively rejected switch after refreshing the pointer',async()=>{
 const onContinue=vi.fn().mockRejectedValueOnce(new LiveApiError('Pointer changed',409)).mockResolvedValue(undefined);
 const view=render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onContinue={onContinue}/>);
 fireEvent.click(await screen.findByRole('button',{name:/Archived piece/}));await screen.findByText('Archived question');fireEvent.click(screen.getByRole('button',{name:'Continue conversation',exact:true}));await screen.findByRole('alert');
 view.rerender(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:9,activeId:current}} onContinue={onContinue}/>);
 fireEvent.click(screen.getByRole('button',{name:'Refresh conversations'}));await screen.findByText('Current question');fireEvent.click(screen.getByRole('button',{name:/Archived piece/}));await screen.findByText('Archived question');fireEvent.click(screen.getByRole('button',{name:'Continue conversation',exact:true}));
 await waitFor(()=>expect(onContinue).toHaveBeenCalledTimes(2));expect(onContinue.mock.calls[1][0].command_id).not.toEqual(onContinue.mock.calls[0][0].command_id);expect(onContinue.mock.calls[1][0].expected_pointer_revision).toBe(9);
});

it('restores legacy Trash entries without continuing',async()=>{
 let status:api.ConversationSummary['status']='trashed';
 const onLifecycle=vi.fn(async(_command,operation)=>{status=operation==='trash'?'trashed':'archived';}),onContinue=vi.fn();
 vi.mocked(api.listConversations).mockImplementation(async(world,filter)=>({
  schema:'dmb_conversation_library_v1',world_id:world,status:filter,
  items:(filter==='recent'?status!=='trashed':filter===status)?[{...meta(current,world),status}]:[],next_before:null,
 }));
 const view=render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onContinue={onContinue} onLifecycle={onLifecycle}/>);
 fireEvent.click(screen.getByRole('button',{name:'Trash',exact:true}));await screen.findByText('In Trash · Read-only transcript');
 expect(screen.queryByRole('button',{name:'Continue conversation',exact:true})).not.toBeInTheDocument();
 view.rerender(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:9,activeId:null}} onContinue={onContinue} onLifecycle={onLifecycle}/>);
 fireEvent.click(screen.getByRole('button',{name:'Restore conversation'}));await waitFor(()=>expect(onLifecycle).toHaveBeenCalledTimes(1));
 expect(onLifecycle.mock.calls[0]).toEqual([expect.objectContaining({expected_pointer_revision:9,expected_active_conversation_id:null}),'restore']);expect(onContinue).not.toHaveBeenCalled();
 await screen.findByText('Conversation restored to Recent.');
 expect(screen.queryByRole('button',{name:/Current piece/})).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Trash',exact:true}));
 await screen.findByText('Saved conversation · Read-only transcript');
});
it('keeps switched chats in Recent and moves only explicitly archived chats into Archived',async()=>{
 let archived=false;
 const onLifecycle=vi.fn(async()=>{archived=true;});
 vi.mocked(api.listConversations).mockImplementation(async(world,status)=>({
  schema:'dmb_conversation_library_v1',world_id:world,status,
  items:status==='recent'?[meta(current,world),...(!archived?[meta(old,world)]:[])]
   :status==='explicitly_archived'&&archived?[{...meta(old,world),library_archived:true}]:[],
  next_before:null,
 }));
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onContinue={vi.fn()} onLifecycle={onLifecycle}/>);
 expect(screen.getByRole('checkbox',{name:'Show archived'})).not.toBeChecked();
 fireEvent.click(await screen.findByRole('button',{name:/Archived piece Saved/}));
 await screen.findByText('Saved conversation · Read-only transcript');
 fireEvent.click(screen.getByText('•••'));
 fireEvent.click(screen.getByRole('button',{name:'Archive conversation'}));
 await screen.findByText('Conversation archived.');
 expect(onLifecycle).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({conversation_id:old,expected_active_conversation_id:current}),'archive');
 expect(screen.queryByRole('button',{name:/Archived piece/})).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('checkbox',{name:'Show archived'}));
 await screen.findByText('Archived conversation · Read-only transcript');
 expect(screen.getByRole('button',{name:'Continue conversation',exact:true})).toBeVisible();
});

it('keeps multi-select across pages, reports partial outcomes, and clears the scope on filter change',async()=>{
 let settled=false;
 vi.mocked(api.listConversations).mockImplementation(async(world,status,before)=>({
  schema:'dmb_conversation_library_v1',world_id:world,status,
  items:status!=='recent'?[]:before?[meta(old,world)]:settled?[meta(old,world)]:[meta(current,world)],
  next_before:status==='recent'&&!before&&!settled?current:null,
 }));
 const onBulkLifecycle=vi.fn(async(plan:BulkConversationPlan)=>{
  settled=true;
  return {applied:[plan.targets[0]],failed:[{target:plan.targets[1],reason:'This conversation has a reply in progress.'}],stopped:[],retry:null};
 });
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onBulkLifecycle={onBulkLifecycle}/>);
 await screen.findByText('Current question');
 fireEvent.click(screen.getByRole('checkbox',{name:'Select Current piece'}));
 fireEvent.click(screen.getByRole('button',{name:'More conversations'}));
 await screen.findByRole('checkbox',{name:'Select Archived piece'});
 expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Search conversations'}));
 const search=screen.getByRole('searchbox',{name:'Search loaded conversations'});
 expect(search).toHaveFocus();
 fireEvent.change(search,{target:{value:'Archived'}});
 fireEvent.click(screen.getByRole('button',{name:'Select shown'}));
 expect(screen.queryByRole('checkbox',{name:'Select Current piece'})).not.toBeInTheDocument();
 expect(screen.getByText('2 selected in Recent (1 outside this view)')).toBeVisible();
 const deleteButton=screen.getByRole('button',{name:'Delete selected permanently'});
 expect(deleteButton).toBeDisabled();
 expect(deleteButton).toHaveAccessibleDescription('Deletion unavailable. Show all selected conversations or clear the selection.');
 fireEvent.click(deleteButton);
 expect(onBulkLifecycle).not.toHaveBeenCalled();
 fireEvent.keyDown(search,{key:'Escape'});
 expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Search conversations'})).toHaveFocus();
 expect(screen.getByRole('checkbox',{name:'Select Current piece'})).toBeChecked();
 fireEvent.click(screen.getByRole('button',{name:'Delete selected permanently'}));
 await screen.findByText('1 permanently deleted. 1 failed. 0 skipped.');
 expect(onBulkLifecycle).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
  worldId:'world-one',operation:'delete',pointer:{revision:8,activeId:current},
  targets:[expect.objectContaining({conversationId:current}),expect.objectContaining({conversationId:old})],
 }),expect.any(Function));
 expect(screen.queryByRole('checkbox',{name:'Select Current piece'})).not.toBeInTheDocument();
 expect(screen.getByRole('checkbox',{name:'Select Archived piece'})).toBeChecked();
 fireEvent.click(screen.getByText('Results by conversation',{exact:true}));
 expect(screen.getByText('Archived piece: This conversation has a reply in progress.')).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Trash',exact:true}));
 expect(screen.queryByRole('checkbox',{name:/^Select /})).not.toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Select shown'})).toBeDisabled();
});

it('explains why a checked conversation cannot be deleted while history loads',async()=>{
 const onBulkLifecycle=vi.fn().mockResolvedValue({applied:[],failed:[],stopped:[],retry:null}),onRefreshHistory=vi.fn();
 const props={worldId:'world-one',onClose:()=>{},onBulkLifecycle,onRefreshHistory};
 const viewer=render(<ConversationLibrary {...props} continueDisabledReason="Conversation history is still loading."/>);
 fireEvent.click(await screen.findByRole('checkbox',{name:'Select Current piece'}));
 const deleteSelected=screen.getByRole('button',{name:'Delete selected permanently'});
 expect(deleteSelected).toBeDisabled();
 expect(deleteSelected).toHaveAccessibleDescription('Deletion unavailable. Conversation history is still loading.');
 vi.mocked(api.listConversations).mockResolvedValueOnce({
  schema:'dmb_conversation_library_v1',world_id:'world-one',status:'recent',
  items:[{...meta(),title:'Renamed piece'}],next_before:null,
 });
 fireEvent.click(screen.getByRole('button',{name:'Refresh conversations'}));
 expect(onRefreshHistory).toHaveBeenCalledTimes(1);
 viewer.rerender(<ConversationLibrary {...props} pointer={{revision:8,activeId:current}}/>);
 expect(deleteSelected).toBeEnabled();
 expect(await screen.findByRole('checkbox',{name:'Select Renamed piece'})).toBeChecked();
 fireEvent.click(deleteSelected);
 expect(onBulkLifecycle).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
  targets:[expect.objectContaining({conversationId:current,title:'Renamed piece'})],
 }),expect.any(Function));
});

const batch:BulkConversationPlan={
 worldId:'world-one',operation:'trash',pointer:{revision:8,activeId:current},
 targets:[
  {conversationId:current,title:'Current piece',commandId:'command-one'},
  {conversationId:old,title:'Old piece',commandId:'command-two'},
 ],
};
it.each([new TypeError('offline'),new LiveApiError('gateway',502),new LiveApiError('timeout',504)])('recovers a lost delete receipt before advancing the pointer (%s)',async error=>{
 const change=vi.fn().mockRejectedValueOnce(error)
  .mockResolvedValueOnce({pointer_revision:9,active_conversation_id:null})
  .mockResolvedValueOnce({pointer_revision:10,active_conversation_id:null});
 const result=await runBulkConversationLifecycle({...batch,operation:'delete'},()=>true,change);
 expect(result.applied).toEqual(batch.targets);
 expect(change.mock.calls[1]).toEqual(change.mock.calls[0]);
 expect(change.mock.calls[2][0]).toMatchObject({command_id:'command-two',expected_pointer_revision:9,expected_active_conversation_id:null});
});

it('limits delete recovery to one replay in the same World',async()=>{
 const change=vi.fn().mockRejectedValue(new TypeError('offline'));
 const plan={...batch,operation:'delete' as const};
 expect((await runBulkConversationLifecycle(plan,()=>true,change)).retry).toEqual({...plan,unconfirmedCommandId:'command-one'});
 expect(change).toHaveBeenCalledTimes(2);
 change.mockClear();
 await runBulkConversationLifecycle(plan,()=>change.mock.calls.length===0,change);
 expect(change).toHaveBeenCalledTimes(1);
});

it.each([[502,403],[504,404]])('keeps a lost %i deletion unconfirmed after replay returns %i',async (gateway,status)=>{
 const change=vi.fn().mockRejectedValueOnce(new LiveApiError('gateway',gateway))
  .mockRejectedValue(new LiveApiError('unavailable',status));
 const first=await runBulkConversationLifecycle({...batch,operation:'delete'},()=>true,change);
 expect(first.stopped).toEqual(batch.targets);
 expect(first.failed).toEqual([]);
 expect(change).toHaveBeenCalledTimes(2);
 const next=await runBulkConversationLifecycle(first.retry!,()=>true,change);
 expect(next).toEqual(first);
 expect(change).toHaveBeenCalledTimes(3);
 expect(change.mock.calls[2]).toEqual(change.mock.calls[0]);
});

it('replays only an unconfirmed command with its original ID and expected pointer',async()=>{
 const change=vi.fn()
  .mockResolvedValueOnce({pointer_revision:9,active_conversation_id:null})
  .mockRejectedValueOnce(new Error('Connection interrupted'))
  .mockResolvedValueOnce({pointer_revision:10,active_conversation_id:null});
 const first=await runBulkConversationLifecycle(batch,()=>true,change);
 expect(first.applied).toEqual([batch.targets[0]]);
 expect(first.stopped).toEqual([batch.targets[1]]);
 const retried=await runBulkConversationLifecycle(first.retry!,()=>true,change);
 expect(retried.applied).toEqual([batch.targets[1]]);
 expect(change.mock.calls[1]).toEqual(change.mock.calls[2]);
 expect(change.mock.calls[2][0]).toMatchObject({world_id:'world-one',command_id:'command-two',expected_pointer_revision:9,expected_active_conversation_id:null});
});

it('stops bulk writes on a stale pointer or departed World and skips a missing target safely',async()=>{
 const change=vi.fn().mockRejectedValueOnce(new LiveApiError('Different pointer',409));
 const stale=await runBulkConversationLifecycle(batch,()=>true,change);
 expect(stale.failed.map(f=>f.target)).toEqual([batch.targets[0]]);
 expect(stale.failed[0].reason).toContain("conversation changed");
 expect(stale.failed[0].reason).not.toContain("Different pointer");
 expect(stale.stopped).toEqual([batch.targets[1]]);
 expect(change).toHaveBeenCalledTimes(1);
 change.mockClear().mockRejectedValueOnce(new LiveApiError('Missing',404)).mockResolvedValueOnce({pointer_revision:9,active_conversation_id:current});
 const partial=await runBulkConversationLifecycle({...batch,operation:'restore'},()=>true,change);
 expect(partial.failed.map(f=>f.target)).toEqual([batch.targets[0]]);
 expect(partial.applied).toEqual([batch.targets[1]]);
 expect(change.mock.calls[0][1]).toBe('restore');
 expect(change.mock.calls[1][0].expected_pointer_revision).toBe(8);
 change.mockClear().mockResolvedValueOnce({pointer_revision:9,active_conversation_id:null});
 let actions=0;
 const departed=await runBulkConversationLifecycle(batch,()=>actions++===0,change);
 expect(departed.stopped).toEqual([batch.targets[1]]);
 expect(change).toHaveBeenCalledTimes(1);
});

it('retries an uncertain restore of a legacy Trash entry with the same command',async()=>{
 const onLifecycle=vi.fn().mockRejectedValueOnce(new Error('Connection lost')).mockResolvedValue(undefined);
 vi.mocked(api.listConversations).mockImplementation(async(world,status)=>({
  schema:'dmb_conversation_library_v1',world_id:world,status,
  items:status==='trashed'?[{...meta(old,world),status:'trashed'}]:[meta(current,world)],next_before:null,
 }));
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onLifecycle={onLifecycle}/>);
 await screen.findByText('Current question');fireEvent.click(screen.getByRole('button',{name:'Trash',exact:true}));
 fireEvent.click(await screen.findByRole('button',{name:'Restore conversation'}));await screen.findByRole('alert');
 fireEvent.click(screen.getByRole('button',{name:'Restore conversation'}));await waitFor(()=>expect(onLifecycle).toHaveBeenCalledTimes(2));
 expect(onLifecycle.mock.calls[1]).toEqual(onLifecycle.mock.calls[0]);
});

it('keeps previews lightweight and loads full saved detail only on request',async()=>{
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);await screen.findByText('Current question');expect(api.readConversationMessages).toHaveBeenCalled();expect(api.readConversationTurns).not.toHaveBeenCalled();expect(screen.queryByText('Trace')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Load saved details'}));await screen.findByText('Full saved details');expect(api.readConversationTurns).toHaveBeenCalledWith('world-one',current,undefined,expect.any(AbortSignal));expect(screen.getByText('Trace')).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Show message preview'}));await screen.findByText(/Saved-message preview/);expect(screen.queryByText('Trace')).not.toBeInTheDocument();
});

it('keeps Continue outside the actions menu and reveals rename and Delete deliberately',async()=>{
 const onContinue=vi.fn(),onLifecycle=vi.fn();render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:current}} onContinue={onContinue} onLifecycle={onLifecycle} onBulkLifecycle={vi.fn()}/>);
 fireEvent.click(await screen.findByRole('button',{name:/Archived piece/}));await screen.findByText('Archived question');
 expect(screen.getByRole('button',{name:'Continue conversation',exact:true})).toBeVisible();expect(screen.getByRole('button',{name:'Delete permanently'})).not.toBeVisible();expect(screen.queryByLabelText('Conversation name')).not.toBeInTheDocument();
 fireEvent.click(screen.getByText('•••'));expect(screen.getByRole('button',{name:'Export with diagnostics'})).toBeVisible();fireEvent.click(screen.getByRole('button',{name:'Rename conversation'}));expect(screen.getByLabelText('Conversation name')).toHaveFocus();
 fireEvent.change(screen.getByLabelText('Conversation name'),{target:{value:'Local rename'}});fireEvent.click(screen.getByRole('button',{name:'Cancel',exact:true}));expect(api.renameConversation).not.toHaveBeenCalled();expect(screen.queryByLabelText('Conversation name')).not.toBeInTheDocument();
});
it('Escape dismisses the actions menu before closing the dialog',async()=>{
 const onClose=vi.fn();render(<ConversationLibrary worldId="world-one" onClose={onClose}/>);await screen.findByText('Current question');const summary=screen.getByText('•••');fireEvent.click(summary);expect(summary.closest('details')).toHaveAttribute('open');fireEvent.keyDown(summary,{key:'Escape'});expect(summary.closest('details')).not.toHaveAttribute('open');expect(onClose).not.toHaveBeenCalled();expect(summary).toHaveFocus();
});

it('disables exports while full details are loading and enables them after the owning read settles',async()=>{
 let finish!:(value:api.LibraryTurns)=>void;vi.mocked(api.readConversationTurns).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);await screen.findByText('Current question');fireEvent.click(screen.getByRole('button',{name:'Load saved details'}));fireEvent.click(screen.getByText('•••'));
 expect(screen.getByRole('button',{name:'Export conversation',exact:true})).toBeDisabled();expect(screen.getByRole('button',{name:'Export with diagnostics'})).toBeDisabled();expect(screen.getByRole('button',{name:'Rename conversation'})).toBeDisabled();
 await act(async()=>finish(page()));await waitFor(()=>expect(screen.getByRole('button',{name:'Export conversation',exact:true})).not.toBeDisabled());
});

it('aborts a superseded list read on filter change and the active read on close',()=>{
 const requests: AbortSignal[]=[];
 vi.mocked(api.listConversations).mockImplementation((_world,_status,_before,signal)=>{
  requests.push(signal!);
  return new Promise(()=>{});
 });
 const {unmount}=render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 fireEvent.click(screen.getByRole('checkbox',{name:'Show archived'}));
 expect(requests.map(signal=>signal.aborted)).toEqual([true,false]);
 unmount();
 expect(requests.map(signal=>signal.aborted)).toEqual([true,true]);
});

it('cancels a pending detail read when the library closes', async () => {
 let pendingSignal: AbortSignal | undefined;
 vi.mocked(api.readConversationMessages).mockImplementation((_world,_id,_before,signal)=>{
  pendingSignal=signal;
  return new Promise(()=>{});
 });
 const {unmount}=render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await waitFor(()=>expect(pendingSignal).toBeDefined());
 expect(pendingSignal?.aborted).toBe(false);
 const modal = screen.getByRole("dialog", { name: "Conversations" });
 const close = vi.spyOn(modal, "close").mockImplementation(() => { expect(modal.isConnected).toBe(true); });
 unmount();
 expect(close).toHaveBeenCalledTimes(1);
 expect(pendingSignal?.aborted).toBe(true);
});

it('loads each view without refetching the selected conversation name',async()=>{
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 fireEvent.click(screen.getByRole('button',{name:'Load saved details'}));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Show message preview'})).toBeEnabled());
 expect(api.readConversationTurns).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole('button',{name:'Show message preview'}));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Load saved details'})).toBeEnabled());
 expect(api.readConversationMessages).toHaveBeenCalledTimes(2);
 expect(api.readConversationName).not.toHaveBeenCalled();
});

it('waits for the pending rename before allowing a view change',async()=>{
 let finish!:(value:api.ConversationSummary)=>void;
 vi.mocked(api.renameConversation).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 fireEvent.click(screen.getByText('•••'));
 fireEvent.click(screen.getByRole('button',{name:'Rename conversation'}));
 fireEvent.change(screen.getByLabelText('Conversation name'),{target:{value:'Updated name'}});
 fireEvent.click(screen.getByRole('button',{name:'Save name'}));
 const toggle=screen.getByRole('button',{name:'Load saved details'});
 expect(toggle).toBeDisabled();
 await act(async()=>finish({...meta(),title:'Updated name',name_revision:1}));
 expect(toggle).toBeEnabled();
 fireEvent.click(toggle);
 await waitFor(()=>expect(api.readConversationTurns).toHaveBeenCalledTimes(1));
 expect(screen.getByRole('button',{name:/Updated name/})).toBeInTheDocument();
});

it('deletes directly from Recent and preserves the active composer',async()=>{
 let deleted=false;
 const onClose=vi.fn(),onContinue=vi.fn(),onLifecycle=vi.fn();
 const onBulkLifecycle=vi.fn(async(plan:BulkConversationPlan)=>{
  deleted=true;
  return {applied:[...plan.targets],failed:[],stopped:[],retry:null};
 });
 vi.mocked(api.listConversations).mockImplementation(async(world,status)=>({
  schema:'dmb_conversation_library_v1',world_id:world,status,
  items:status==='recent'&&!deleted?[meta(current,world)]:[],next_before:null,
 }));
 render(<><textarea aria-label="Unsent draft" defaultValue="Keep my draft"/><ConversationLibrary
  worldId="world-one" onClose={onClose} pointer={{revision:8,activeId:current}}
  onContinue={onContinue} onLifecycle={onLifecycle} onBulkLifecycle={onBulkLifecycle}/></>);
 await screen.findByText('Current question');
 fireEvent.click(screen.getByText('•••'));
 const trigger=screen.getByRole('button',{name:'Delete permanently'});
 fireEvent.click(trigger);
 await screen.findByText('No recent conversations.');
 expect(onBulkLifecycle).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
  worldId:'world-one',operation:'delete',pointer:{revision:8,activeId:current},
  targets:[expect.objectContaining({conversationId:current})],
 }),expect.any(Function));
 expect(screen.queryByText('Current question')).not.toBeInTheDocument();
 expect(screen.getByRole('dialog',{name:'Conversations'})).toHaveAttribute('open');
 expect(screen.getByLabelText('Unsent draft')).toHaveValue('Keep my draft');
 expect(onClose).not.toHaveBeenCalled();
 expect(onContinue).not.toHaveBeenCalled();
 expect(onLifecycle).not.toHaveBeenCalled();
});

it('deletes selected cross-page Trash targets and retries unconfirmed deletion with the original command',async()=>{
 vi.mocked(api.listConversations).mockImplementation(async(world,status,before)=>({
  schema:'dmb_conversation_library_v1',world_id:world,status,
  items:status==='trashed'?[{...meta(before?old:current,world),status:'trashed'}]:[],
  next_before:status==='trashed'&&!before?current:null,
 }));
 const change=vi.fn()
  .mockResolvedValueOnce({pointer_revision:9,active_conversation_id:null})
  .mockRejectedValueOnce(new LiveApiError('Purge pending',503))
  .mockResolvedValueOnce({pointer_revision:10,active_conversation_id:null});
 const onBulkLifecycle=vi.fn((plan:BulkConversationPlan,isCurrent:()=>boolean)=>runBulkConversationLifecycle(plan,isCurrent,change));
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}} pointer={{revision:8,activeId:null}} onBulkLifecycle={onBulkLifecycle}/>);
 fireEvent.click(screen.getByRole('button',{name:'Trash',exact:true}));
 await screen.findByText('Current question');
 fireEvent.click(screen.getByRole('checkbox',{name:'Select Current piece'}));
 fireEvent.click(screen.getByRole('button',{name:'More conversations'}));
 fireEvent.click(await screen.findByRole('checkbox',{name:'Select Archived piece'}));
 fireEvent.click(screen.getByRole('button',{name:'Delete selected permanently'}));
 await screen.findByText('1 permanently deleted. 0 failed. 1 unconfirmed or waiting.');
 expect(screen.queryByText(/Show all selected conversations/)).not.toBeInTheDocument();
 expect(screen.getByRole('checkbox',{name:'Show archived'})).toBeDisabled();
 fireEvent.click(screen.getByRole('button',{name:'Retry unconfirmed action'}));
 await screen.findByText('2 permanently deleted. 0 failed. 0 skipped.');
 expect(change.mock.calls[2]).toEqual(change.mock.calls[1]);
 expect(change.mock.calls[2]).toEqual([
  expect.objectContaining({conversation_id:old,expected_pointer_revision:9,expected_active_conversation_id:null}),'delete',
 ]);
});

it('reuses the transcript during search and refreshes it on selection and detail changes',async()=>{
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 const group=vi.spyOn(attempts,'groupRetryLineage');
 const dates=vi.spyOn(Date.prototype,'toLocaleDateString');
 try {
  fireEvent.click(screen.getByRole('button',{name:'Search conversations'}));
  const search=screen.getByRole('searchbox',{name:'Search loaded conversations'});
  for(const value of ['a','ar',' ArC ']) fireEvent.change(search,{target:{value}});
  expect(screen.queryByRole('button',{name:/Current piece/})).toBeNull();
  expect(screen.getByText('Current question')).toBeVisible();
  expect(dates).not.toHaveBeenCalled();
  expect(group).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:/Archived piece/}));
  await screen.findByText('Archived question');
  fireEvent.click(screen.getByRole('button',{name:'Load saved details'}));
  await screen.findByText('Trace');
 } finally { dates.mockRestore(); group.mockRestore(); }
});

it('keeps the transcript after a failed refresh but clears it when retry returns an empty list',async()=>{
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}} onBulkLifecycle={vi.fn()} pointer={{revision:1,activeId:current}}/>);
 await screen.findByText('Current question');
 vi.mocked(api.listConversations).mockRejectedValueOnce(new Error('Offline')).mockResolvedValueOnce({
  schema:'dmb_conversation_library_v1',world_id:'world-one',status:'recent',items:[],next_before:null,
 });
 fireEvent.click(screen.getByRole('button',{name:'Refresh conversations'}));
 const retry=await screen.findByRole('button',{name:'Retry list'});
 expect(screen.getByText('Current question')).toBeVisible();
 fireEvent.click(retry);
 await screen.findByText('No recent conversations.');
 expect(screen.queryByText('Current question')).not.toBeInTheDocument();
 expect(screen.queryByLabelText('Conversation actions')).not.toBeInTheDocument();
 expect(api.readConversationMessages).toHaveBeenCalledTimes(1);
});

it('cancels an unfinished transcript when a fresh list is empty and ignores late completion',async()=>{
 let finish!:(value:ReturnType<typeof messages>)=>void;
 vi.mocked(api.readConversationMessages).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Loading messages…');
 const signal=vi.mocked(api.readConversationMessages).mock.calls[0][3];
 vi.mocked(api.listConversations).mockResolvedValueOnce({
  schema:'dmb_conversation_library_v1',world_id:'world-one',status:'recent',items:[],next_before:null,
 });
 fireEvent.click(screen.getByRole('button',{name:'Refresh conversations'}));
 await screen.findByText('No recent conversations.');
 expect(signal?.aborted).toBe(true);
 await act(async()=>finish(messages()));
 expect(screen.queryByText('Current question')).not.toBeInTheDocument();
 expect(screen.queryByText('Loading messages…')).not.toBeInTheDocument();
});

it('keeps the reader when only the continuation page is empty',async()=>{
 const first={schema:'dmb_conversation_library_v1' as const,world_id:'world-one',status:'recent' as const,items:[meta()],next_before:'cursor'};
 vi.mocked(api.listConversations).mockResolvedValueOnce(first).mockResolvedValueOnce({...first,items:[],next_before:null});
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 fireEvent.click(screen.getByRole('button',{name:'More conversations'}));
 await waitFor(()=>expect(screen.queryByText('More conversations')).not.toBeInTheDocument());
 expect(screen.getByText('Current question')).toBeVisible();
 expect(api.readConversationMessages).toHaveBeenCalledTimes(1);
});

it("keeps reply qualifications in the saved preview and full details",async()=>{
 const limit="The retrieved evidence does not establish all the requested details.";
 const assistant_text="The **crossing** is closed.\n"+limit;
 vi.mocked(api.readConversationMessages).mockResolvedValueOnce({...messages(),messages:[{...messages().messages[0],assistant_text}]});
 vi.mocked(api.readConversationTurns).mockResolvedValueOnce({...page(),turns:[{...page().turns[0],assistant_text}]});
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText("Current question");
 const check=()=>{
  const title=screen.getByText("crossing",{selector:"strong"});
  expect(title.closest("p")).toHaveTextContent(limit);
 };
 check();
 fireEvent.click(screen.getByRole("button",{name:"Load saved details"}));
 await screen.findByText("Full saved details");
 check();
});

const prep:api.CreativeEntry={
 adoption_id:old,revision_sha256:'a'.repeat(64),adopted_at:meta().created_at,revised_at:meta().updated_at,can_undo:false,
 origins:[{conversation:current,turn:'33333333-3333-4333-8333-333333333333',sequence:1},{conversation:current,turn:old,sequence:2}],
 choice:{adopted:'Glass bells',rejected:['Drums'],unresolved:['Who rings them?']},
};
it('loads private choices on demand, edits the displayed revision and returns to its origin',async()=>{
 const load=vi.mocked(api.creativeChoices).mockResolvedValueOnce([prep]).mockResolvedValueOnce([
   {...prep,choice:{...prep.choice,adopted:'Silver bells'},can_undo:true},
 ]);
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 expect(load).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'GM choices'}));
 await screen.findByText('Glass bells');
 fireEvent.click(screen.getByRole('button',{name:'Edit'}));
 fireEvent.change(screen.getByLabelText('Use in prep'),{target:{value:'Silver bells'}});
 fireEvent.click(screen.getByRole('button',{name:'Save choice'}));
 await screen.findByText('Silver bells');
 expect(load).toHaveBeenLastCalledWith('world-one',expect.anything(),{entry:prep,operation:'correct',
   replacement:{adopted:'Silver bells',rejected:['Drums'],unresolved:['Who rings them?']}});
 fireEvent.click(screen.getByText('Source messages'));
 fireEvent.click(screen.getByText('Offer · Message 1'));
 await screen.findByText('Current question');
 expect(screen.queryByText('Silver bells')).toBeNull();
 expect(document.activeElement).toHaveAttribute('data-choice-origin');
});
it('keeps failed private changes out of other Worlds and never retries an uncertain write',async()=>{
 const load=vi.mocked(api.creativeChoices).mockResolvedValueOnce([prep]).mockRejectedValueOnce(new Error('secret'));
 const {rerender}=render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 fireEvent.click(screen.getByRole('button',{name:'GM choices'}));
 fireEvent.click(await screen.findByRole('button',{name:'Forget'}));
 expect(load).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole('button',{name:'Forget choice'}));
 expect(await screen.findByRole('alert')).toHaveTextContent('Reload');
 expect(screen.queryByText('secret')).toBeNull();
 expect(screen.queryByText('Glass bells')).toBeNull();
 rerender(<ConversationLibrary worldId="world-two" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 expect(load).toHaveBeenCalledTimes(2);
});
it('keeps the chosen source focused when the initial library list arrives late',async()=>{
 let release!:()=>void;
 const ready=new Promise<void>(resolve=>{release=resolve;});
 vi.mocked(api.listConversations).mockImplementationOnce(async(world,status)=>{
  await ready;
  return {schema:'dmb_conversation_library_v1',world_id:world,status,items:[meta(current),meta(old)],next_before:null};
 });
 vi.mocked(api.creativeChoices).mockResolvedValueOnce([{...prep,origins:prep.origins.map(o=>({...o,conversation:old}))}]);
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 fireEvent.click(screen.getByRole('button',{name:'GM choices'}));
 fireEvent.click(await screen.findByText('Source messages'));
 fireEvent.click(screen.getByText('Offer · Message 1'));
 await screen.findByText('Archived question');
 await act(async()=>{release();await ready;});
 expect(screen.queryByText('Current question')).toBeNull();
 expect(document.activeElement).toHaveTextContent('Archived question');
});

it('edits a rejection without inventing a positive choice',async()=>{
 const entry={...prep,choice:{rejected:['Drums'],unresolved:['Who rings the bell?']}};
 const load=vi.mocked(api.creativeChoices).mockResolvedValueOnce([entry]).mockResolvedValueOnce([]);
 render(<ConversationLibrary worldId="world-one" onClose={()=>{}}/>);
 await screen.findByText('Current question');
 fireEvent.click(screen.getByRole('button',{name:'GM choices'}));
 await screen.findByText('Ruled out');
 fireEvent.click(screen.getByRole('button',{name:'Edit'}));
 expect(screen.queryByLabelText('Use in prep')).toBeNull();
 const field=screen.getByLabelText('Leave out 1');
 const save=screen.getByRole('button',{name:'Save choice'}) as HTMLButtonElement;
 fireEvent.change(field,{target:{value:'  '}});
 expect(save.disabled).toBe(true);
 fireEvent.change(field,{target:{value:'Loud drums'}});
 fireEvent.click(save);
 await screen.findByText('No choices recorded here yet.');
 expect(load.mock.calls[1][2]).toEqual({entry,operation:'correct',replacement:{
   rejected:['Loud drums'],unresolved:['Who rings the bell?']}});
});
