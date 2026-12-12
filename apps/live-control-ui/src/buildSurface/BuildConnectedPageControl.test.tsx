import {listWorkspaceDocuments} from '../api/liveApi';
import {PlanConnectedPageContinuation} from '../shared/PlanConnectedPageContinuation';
import {ConversationComposerDraftProvider,useConversationComposerDrafts,composerDraftStorageKey} from '../agentInteraction/conversationComposerDrafts';
import {ConnectedPageReviewControl} from '../shared/ConnectedPageReviewControl';
import type {ReactElement,ReactNode} from 'react';
import {SurfaceContextProvider} from '../surfaceInteraction/contextHost/SurfaceContextProvider';
import {SurfaceContextHost} from '../surfaceInteraction/contextHost/SurfaceContextHost';
import {Editor} from '@tiptap/core';
import StarterKit from '@tiptap/starter-kit';
import {webcrypto} from 'node:crypto';
import {act,cleanup,fireEvent,render as testingRender,screen,waitFor} from '@testing-library/react';
import {afterEach,beforeAll,beforeEach,describe,expect,it,vi} from 'vitest';
import {useConnectedPageReviewHost,type ConnectedPageReviewSeed} from '../shared/connectedPageReviewHost';
import {BuildConnectedPageControl} from './BuildConnectedPageControl';
import * as api from '../api/connectedPageApi';
import * as workflow from './connectedPageAuthoring';
import {ConversationConnectedPageReview} from '../planSurface/components/ConversationConnectedPageReview';
import {getAgentConnectedPageOrigin,listWorkspaceDocuments,getNativeNamedClasses,postManagedWorldGraphProjection,getGraphObjectAuthoringKinds} from '../api/liveApi';
import type {ConnectedPageIntent,ConnectedPageOperation} from '../api/connectedPageApi';
const state=vi.hoisted(()=>({session:null as any,setPaneOpen:vi.fn()}));
vi.mock('../markdownCanvas/MarkdownCanvasSession',()=>({useOptionalMarkdownCanvasSession:()=>state.session}));
vi.mock('../agentInteraction/AgentInteractionProvider',()=>({useOptionalAgentInteraction:()=>({setPaneOpen:state.setPaneOpen})}));
vi.mock('../api/liveApi',async original=>({...await original<typeof import('../api/liveApi')>(),getNativeNamedClasses:vi.fn(),postManagedWorldGraphProjection:vi.fn(),getAgentConnectedPageOrigin:vi.fn(),getGraphObjectAuthoringKinds:vi.fn(),listWorkspaceDocuments:vi.fn()}));
vi.mock('../api/connectedPageApi',async original=>({...await original<typeof import('../api/connectedPageApi')>(),prepareConnectedPage:vi.fn(),confirmConnectedPage:vi.fn(),recoverConnectedPage:vi.fn(),readConnectedPageForPage:vi.fn()}));
const source='11111111-1111-4111-8111-111111111111',page='22222222-2222-4222-8222-222222222222';
let editor:Editor;
function render(ui:ReactElement){return testingRender(ui,{wrapper:({children}:{children:ReactNode})=><SurfaceContextProvider><SurfaceContextHost/>{children}</SurfaceContextProvider>});}
function catalog(nodes:{nodeId:string;label:string;kind:string}[]):any {
 return {schema:'dmb_native_named_classes_v1',scope:{managed_world_id:'elderwyld',native_world_id:'elderwyld',binding_version:3,revision_id:'rev:fixture',scope_mode:'world',campaign_id:null},
  identity:{space_id:'elderwyld',revision_id:'rev:fixture'},completeness:{status:'complete',reason:null},
  objects:nodes.map(n=>({id:n.nodeId,names:[n.label],classes:[n.kind==='character'?'dungeonbuddy:character':'dnd5e:'+n.kind]}))};
}
function operation(request:ConnectedPageIntent,phase:'prepared'|'complete'='prepared'):ConnectedPageOperation{
 return {schema:'dmb_connected_page_operation_v3',operation_id:request.operation_id,phase,intent:request,
  page:{document_id:page,world_id:'elderwyld',campaign_id:'elderwyld',kind:'worldbuilding_source',status:'active',connected_page_operation_id:request.operation_id,revision:2} as any,
  initial_source:{documentId:page,revision:2,contentSha256:'b'.repeat(64)},prepared:{confirm_token:'sealed',assertions_preview:[]},
  receipt:phase==='complete'?{committed:true,created_node_ids:{place:'native-place'},native_world_id:'elderwyld',published_revision_id:'rev:child',publication_id:'dmb-connected-page:v1:'+request.operation_id}:null,
  connections:phase==='complete'?{place_node_id:'native-place',person_node_id:request.person?.node_id??null,relationships:request.relationships}:null};
}
beforeAll(()=>{Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value(this:HTMLDialogElement){this.setAttribute('open','');}});});
beforeEach(()=>{
 vi.clearAllMocks();sessionStorage.clear();vi.stubGlobal('crypto',webcrypto);
 editor=new Editor({extensions:[StarterKit],content:'<p><strong>Brin’s Blacksmithy</strong>: Repairs gear.</p>'});
 editor.commands.setTextSelection({from:1,to:1+'Brin’s Blacksmithy'.length});vi.spyOn(editor.view,'coordsAtPos').mockReturnValue({left:100,right:100,top:100,bottom:120});
 state.session={editor,record:{document_id:source,world_id:'elderwyld',campaign_id:'elderwyld',kind:'worldbuilding_source'},snapshot:{loaded_revision:31,content_sha256:'a'.repeat(64)},dirty:true,activeCommand:null};
 vi.mocked(listWorkspaceDocuments).mockResolvedValue({records:[{document_id:source,world_id:'elderwyld',title:'Edge',kind:'worldbuilding_source',status:'active'}]} as any);
 vi.mocked(getNativeNamedClasses).mockResolvedValue(catalog([{nodeId:'ent:brin',label:'Brin',kind:'character'}]));
 vi.mocked(api.prepareConnectedPage).mockImplementation(async request=>operation(request));
 vi.mocked(api.confirmConnectedPage).mockImplementation(async value=>operation(value.intent,'complete'));
 vi.mocked(api.recoverConnectedPage).mockImplementation(async request=>operation(request));
});
afterEach(()=>{cleanup();editor.destroy();vi.restoreAllMocks();});
async function open(){fireEvent.click(screen.getByRole('button',{name:'＋ New page'}));await screen.findByRole('dialog',{name:'New page from selection'});await waitFor(()=>expect(screen.queryByText('Finding existing people and places…')).not.toBeInTheDocument());fireEvent.change(screen.getByLabelText('Location'),{target:{value:'__new__'}});}
async function connections(){fireEvent.change(screen.getByLabelText('Person identity'),{target:{value:'ent:brin'}});
 fireEvent.click(screen.getByRole('checkbox',{name:'Brin owns Brin’s Blacksmithy'}));fireEvent.click(screen.getByRole('checkbox',{name:'Brin operates Brin’s Blacksmithy'}));}
it('defaults a fresh page to a new location after checking there are no existing matches',async()=>{
 vi.mocked(getNativeNamedClasses).mockResolvedValue(catalog([]));
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);
 fireEvent.click(screen.getByRole('button',{name:'＋ New page'}));
 const location=await screen.findByRole('combobox',{name:'Location'});
 await waitFor(()=>expect(screen.queryByText('Finding existing people and places…')).not.toBeInTheDocument());
 expect(location).toHaveValue('__new__');expect(location).toBeRequired();
 expect(screen.getByRole('textbox',{name:'Page title'})).toBeRequired();
 expect(location).toHaveAccessibleDescription('Create a new Graph location for this page, or link it to an existing location.');
 expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled();
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await waitFor(()=>expect(api.prepareConnectedPage).toHaveBeenCalledTimes(1));
 expect(vi.mocked(api.prepareConnectedPage).mock.calls[0][0].place).toEqual({node_id:null,label:'Brin’s Blacksmithy',kind:'location'});
});
it('uses an explicitly selected existing location and retires it when the page title changes',async()=>{
 vi.mocked(getNativeNamedClasses).mockResolvedValue(catalog([{nodeId:'ent:shop',label:'Brin’s Blacksmithy',kind:'location'}]));
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.change(screen.getByRole('combobox',{name:'Location'}),{target:{value:'ent:shop'}});
 expect(screen.getByRole('combobox',{name:'Location'})).toHaveValue('ent:shop');
 fireEvent.change(screen.getByRole('textbox',{name:'Page title'}),{target:{value:'New Bath House'}});
 await waitFor(()=>expect(screen.getByRole('combobox',{name:'Location'})).toHaveValue('__new__'));
 expect(screen.getByRole('option',{name:'New location: New Bath House'})).toBeInTheDocument();
});
it('reviews exact existing Brin and both relationships before one create/confirm, preserving the dirty source',async()=>{
 const select=vi.fn(async()=>true),before=editor.getJSON();
 render(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);await open();await connections();
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();expect(api.confirmConnectedPage).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await waitFor(()=>expect(select).toHaveBeenCalledWith(page,expect.any(Function),undefined));
 const request=vi.mocked(api.prepareConnectedPage).mock.calls[0][0];
 expect(request.person).toEqual({node_id:'ent:brin',label:'Brin',kind:'npc'});expect(request.relationships).toEqual(['owns','operates']);
 expect(request.origin.selected_text).toBe('Brin’s Blacksmithy');expect(JSON.parse(request.origin.editor_json)).toEqual(before);
 expect(postManagedWorldGraphProjection).not.toHaveBeenCalled();expect(getNativeNamedClasses).toHaveBeenCalledWith('elderwyld',expect.any(AbortSignal));
 expect(editor.getJSON()).toEqual(before);expect(api.prepareConnectedPage).toHaveBeenCalledTimes(1);expect(api.confirmConnectedPage).toHaveBeenCalledTimes(1);
 expect(sessionStorage.getItem(workflow.connectedPageRecoveryKey('elderwyld',source))).toBeNull();
});
it('retains exact request before dispatch and requires deliberate retry after reload',async()=>{
 const select=vi.fn(async()=>true);let original:ConnectedPageIntent;
 vi.mocked(api.prepareConnectedPage).mockImplementationOnce(async request=>{original=request;
  expect(workflow.readConnectedPageRecovery('elderwyld',source)).toEqual(request);throw new Error('Connection lost');});
 let view=render(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));await screen.findByText('Connection lost');
 view.unmount();view=render(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);
 await screen.findByRole('button',{name:'Resume page creation'});expect(api.prepareConnectedPage).toHaveBeenCalledTimes(1);expect(api.confirmConnectedPage).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Resume page creation'}));fireEvent.click(await screen.findByRole('button',{name:'↻ Retry'}));
 await waitFor(()=>expect(select).toHaveBeenCalledWith(page,expect.any(Function),undefined));expect(vi.mocked(api.prepareConnectedPage).mock.calls[1][0]).toEqual(original!);
});
it('queues build out only after exact page activation and leaves writer authority to the conversation',async()=>{
 const queued=vi.spyOn(workflow,'queueConnectedPageBuildOut').mockImplementation(()=>{}),select=vi.fn(async()=>true);
 render(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.click(screen.getByRole('radio',{name:'Build out — let Buddy develop it'}));fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await waitFor(()=>expect(queued).toHaveBeenCalledTimes(1));expect(select).toHaveBeenCalledBefore(queued);expect(state.setPaneOpen).toHaveBeenCalledWith(true);
});
it('keeps the completed request when activation fails, without queueing generation',async()=>{
 const queued=vi.spyOn(workflow,'queueConnectedPageBuildOut').mockImplementation(()=>{});
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>false)} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.click(screen.getByRole('radio',{name:'Build out — let Buddy develop it'}));fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await screen.findByText('The page was created. Open it again to continue.');expect(queued).not.toHaveBeenCalled();
 expect(workflow.readConnectedPageRecovery('elderwyld',source)).not.toBeNull();
});
it('refuses a source edited after capture before any request',async()=>{
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);await open();
 act(()=>{editor.commands.insertContent('changed');});fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await screen.findByText('The source changed. Close this form and select the passage again.');expect(api.prepareConnectedPage).not.toHaveBeenCalled();
});
it('retains an uncertain request even when its recovery read returns not found',async()=>{
 const {LiveApiError}=await import('../api/liveApi');
 vi.mocked(api.prepareConnectedPage).mockRejectedValueOnce(new LiveApiError('Saved source changed',409));
 vi.mocked(api.recoverConnectedPage).mockRejectedValue(new LiveApiError('Not found',404));
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await screen.findByText('Saved source changed');
 expect(screen.queryByRole('button',{name:'Choose a new selection'})).not.toBeInTheDocument();
 expect(workflow.readConnectedPageRecovery('elderwyld',source)).not.toBeNull();expect(api.prepareConnectedPage).toHaveBeenCalledTimes(1);
});
it('does not dispatch creation when this tab cannot retain its exact request',async()=>{
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);await open();
 vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Storage unavailable');});
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));await screen.findByText('Storage unavailable');
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();expect(api.confirmConnectedPage).not.toHaveBeenCalled();
});

it.each(['document','world','unmount'] as const)('does not activate or confirm a late prepare after %s departure',async departure=>{
 let finish!:(value:ConnectedPageOperation)=>void;let request!:ConnectedPageIntent;
 vi.mocked(api.prepareConnectedPage).mockImplementation(value=>{request=value;return new Promise(resolve=>{finish=resolve;});});
 const select=vi.fn(async()=>true),view=render(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));await waitFor(()=>expect(api.prepareConnectedPage).toHaveBeenCalledTimes(1));
 if(departure==='unmount')view.unmount();else{state.session={...state.session,record:{...state.session.record,[departure==='world'?'world_id':'document_id']:'other'}};view.rerender(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);}
 await act(async()=>{finish(operation(request));});expect(api.confirmConnectedPage).not.toHaveBeenCalled();expect(select).not.toHaveBeenCalled();
 expect(workflow.readConnectedPageRecovery('elderwyld',source)).not.toBeNull();
});
it('does not navigate on late confirmation after leaving the source',async()=>{
 let finish!:(value:ConnectedPageOperation)=>void;let prepared!:ConnectedPageOperation;
 vi.mocked(api.confirmConnectedPage).mockImplementation(value=>{prepared=value;return new Promise(resolve=>{finish=resolve;});});
 const select=vi.fn(async()=>true),view=render(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));await waitFor(()=>expect(api.confirmConnectedPage).toHaveBeenCalledTimes(1));
 state.session={...state.session,record:{...state.session.record,document_id:'other'}};view.rerender(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);
 await act(async()=>{finish(operation(prepared.intent,'complete'));});expect(select).not.toHaveBeenCalled();
});

it('distinguishes same-name canonical people before review',async()=>{
 vi.mocked(getNativeNamedClasses).mockResolvedValue(catalog([{nodeId:'ent:brin',label:'Brin',kind:'character'},{nodeId:'ent:other-brin',label:'Brin',kind:'npc'}]));
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);await open();
 expect(screen.getByRole('option',{name:'Existing: Brin (ent:brin)'})).toBeInTheDocument();
 expect(screen.getByRole('option',{name:'Existing: Brin (ent:other-brin)'})).toBeInTheDocument();
});

it('hosts relationships and origin only in Page details, without a generation action',async()=>{
 const request={operation_id:'33333333-3333-4333-8333-333333333333',world_id:'elderwyld',title:'Brin’s Blacksmithy',origin:{document_id:source,revision:31,content_sha256:'a'.repeat(64)},place:{node_id:null,label:'Brin’s Blacksmithy',kind:'location'},person:{node_id:'ent:brin',label:'Brin',kind:'npc'},relationships:['owns','operates'],mode:'scaffold',instructions:''} as ConnectedPageIntent;
 state.session.record={...state.session.record,document_id:page,connected_page_operation_id:request.operation_id};
 vi.mocked(api.readConnectedPageForPage).mockResolvedValue(operation(request,'complete'));
 const host=document.createElement('div');document.body.appendChild(host);
 try{
  const view=render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()} relationshipsHost={host}/>);
  const summary=await screen.findByText('Relationships & origin');expect(host.contains(summary)).toBe(true);fireEvent.click(summary);
  expect(screen.getByRole('link',{name:'Original passage'})).toHaveAttribute('href',expect.stringContaining(source));
  expect(screen.queryByRole('button',{name:'Build out this page'})).not.toBeInTheDocument();
  view.rerender(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()} relationshipsHost={null}/>);
  expect(screen.queryByText('Relationships & origin')).not.toBeInTheDocument();
 }finally{host.remove();}
});

const reviewSeed:ConnectedPageReviewSeed={worldId:'elderwyld',ownerDocumentId:source,sourceTurnId:'turn',proposal:{kind:'connected_page',title:'Copper Workshop',read_id:page,quote:'Copper',person_label:null,relationships:[],instructions:'A practical workshop'},origin:{kind:'saved_page_excerpt',document_id:page,revision:7,content_sha256:'b'.repeat(64),line_start:3,line_end:3,selected_text:'Copper House keeps a lantern.'}};
function ReviewProbe(){const host=useConnectedPageReviewHost('elderwyld',source);return <button disabled={!host} onClick={()=>host!.open(reviewSeed)}>Open provided review</button>;}
it('ignores a closed review lookup after a fresh lookup succeeds',async()=>{
 let finish!:(value:ReturnType<typeof catalog>)=>void;
 vi.mocked(getNativeNamedClasses).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
 render(<><BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/><ReviewProbe/></>);
 fireEvent.click(screen.getByRole('button',{name:'Open provided review'}));
 fireEvent.click(screen.getByRole('button',{name:'Close new page'}));
 expect(vi.mocked(getNativeNamedClasses).mock.calls[0][1]?.aborted).toBe(true);
 fireEvent.click(screen.getByRole('button',{name:'Resume page review'}));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled());
 await act(async()=>finish(catalog([{nodeId:'ent:stale',label:'Copper Workshop',kind:'location'}])));
 expect(screen.queryByRole('option',{name:/ent:stale/})).toBeNull();
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();
});

it('retains edited cross-page review through reload, then creates once with no source mutation',async()=>{
 const select=vi.fn(async()=>true),before=editor.getJSON();let view=render(<><BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/><ReviewProbe/></>);
 fireEvent.click(screen.getByRole('button',{name:'Open provided review'}));await screen.findByRole('dialog',{name:'New page from selection'});
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();fireEvent.change(screen.getByLabelText('Page title'),{target:{value:'Copper Lantern Workshop'}});
 fireEvent.click(screen.getByRole('button',{name:'Close new page'}));view.unmount();
 view=render(<><BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/><ReviewProbe/></>);
 const resume=await screen.findByRole('button',{name:'Resume page review'});
 expect(getNativeNamedClasses).toHaveBeenCalledOnce();
 fireEvent.click(resume);
 expect(getNativeNamedClasses).toHaveBeenCalledTimes(2);
 expect(screen.getByLabelText('Page title')).toHaveValue('Copper Lantern Workshop');
 fireEvent.change(screen.getByLabelText('Location'),{target:{value:'__new__'}});await waitFor(()=>expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled());fireEvent.click(screen.getByRole('button',{name:'Create page'}));await waitFor(()=>expect(select).toHaveBeenCalledWith(page,expect.any(Function),undefined));
 const request=vi.mocked(api.prepareConnectedPage).mock.calls[0][0];expect(request.origin).toEqual(reviewSeed.origin);expect(request.title).toBe('Copper Lantern Workshop');expect(api.confirmConnectedPage).toHaveBeenCalledTimes(1);expect(editor.getJSON()).toEqual(before);
});
it('recovers the same cross-page operation after an uncertain prepare without duplicating its identity',async()=>{
 vi.mocked(api.prepareConnectedPage).mockRejectedValueOnce(new Error('Connection lost'));
 let view=render(<><BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/><ReviewProbe/></>);
 fireEvent.click(screen.getByRole('button',{name:'Open provided review'}));fireEvent.change(screen.getByLabelText('Location'),{target:{value:'__new__'}});await waitFor(()=>expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled());fireEvent.click(screen.getByRole('button',{name:'Create page'}));await screen.findByText('Connection lost');
 const first=vi.mocked(api.prepareConnectedPage).mock.calls[0][0];expect(workflow.readConnectedPageRecovery('elderwyld',source)).toEqual(first);view.unmount();
 view=render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);fireEvent.click(await screen.findByRole('button',{name:'Resume page creation'}));fireEvent.click(screen.getByRole('button',{name:'↻ Retry'}));await waitFor(()=>expect(api.prepareConnectedPage).toHaveBeenCalledTimes(2));expect(vi.mocked(api.prepareConnectedPage).mock.calls[1][0]).toEqual(first);
});

it('connects the actual conversation review card to the shared form without an editor selection',async()=>{
 const body='| Name | Task |\n| Copper House | Repair lantern |\n',hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(body))),b=>b.toString(16).padStart(2,'0')).join('');
 const proposal={...reviewSeed.proposal,quote:'Copper House | Repair lantern'};
 vi.mocked(getAgentConnectedPageOrigin).mockResolvedValue({schema:'dmb_agent_connected_page_origin_v1',world_id:'elderwyld',turn_id:'turn',read_id:proposal.read_id,origin:{kind:'saved_page_excerpt',document_id:page,revision:7,content_sha256:hash,line_start:2,line_end:2,selected_text:'| Copper House | Repair lantern |'}});
 editor.commands.setTextSelection(1);const before=editor.getJSON(),select=vi.fn(async()=>true);
 render(<><BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/><ConversationConnectedPageReview worldId='elderwyld' documentId={source} turnId='turn' proposal={proposal} disabled={false}/></>);
 fireEvent.click(screen.getByRole('button',{name:'Review new page'}));await screen.findByLabelText('Page title');expect(api.prepareConnectedPage).not.toHaveBeenCalled();
 fireEvent.change(screen.getByLabelText('Page title'),{target:{value:'Reviewed Copper Workshop'}});fireEvent.change(screen.getByLabelText('Location'),{target:{value:'__new__'}});await waitFor(()=>expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled());fireEvent.click(screen.getByRole('button',{name:'Create page'}));await waitFor(()=>expect(select).toHaveBeenCalledWith(page,expect.any(Function),undefined));
 expect(vi.mocked(api.prepareConnectedPage).mock.calls[0][0]).toMatchObject({title:'Reviewed Copper Workshop',origin:{kind:'saved_page_excerpt',document_id:page,line_start:2,line_end:2,selected_text:'| Copper House | Repair lantern |'}});expect(editor.getJSON()).toEqual(before);
});

it('retains the exact request after rejection and an absent recovery result',async()=>{
 vi.mocked(api.prepareConnectedPage).mockRejectedValue(new (await import('../api/liveApi')).LiveApiError('Saved source changed',409));
 vi.mocked(api.recoverConnectedPage).mockRejectedValue(new (await import('../api/liveApi')).LiveApiError('Not found',404));
 render(<><BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/><ReviewProbe/></>);
 fireEvent.click(screen.getByRole('button',{name:'Open provided review'}));fireEvent.change(screen.getByLabelText('Location'),{target:{value:'__new__'}});await waitFor(()=>expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled());fireEvent.click(screen.getByRole('button',{name:'Create page'}));await screen.findByText('Saved source changed');
 expect(screen.queryByRole('button',{name:'Start a fresh review'})).not.toBeInTheDocument();expect(workflow.readConnectedPageRecovery('elderwyld',source)?.operation_id).toBe(vi.mocked(api.prepareConnectedPage).mock.calls[0][0].operation_id);
});

it('opens relationship review from the shared selection toolbar only on a saved page',async()=>{
 localStorage.clear();Object.defineProperty(navigator,'locks',{configurable:true,value:{request:async(_key:string,fn:()=>unknown)=>fn()}});
 vi.mocked(getGraphObjectAuthoringKinds).mockResolvedValue({objectKinds:['npc','location']});
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);
 fireEvent.click(screen.getByRole('button',{name:'Relationship'}));expect(await screen.findByRole('alert')).toHaveTextContent('Save the page');expect(screen.queryByRole('dialog',{name:'Review relationship'})).not.toBeInTheDocument();
 const serialize=vi.spyOn(editor,'getJSON');
 state.session.dirty=false;fireEvent.click(screen.getByRole('button',{name:'Relationship'}));await screen.findByRole('dialog',{name:'Review relationship'});expect(await screen.findByLabelText('Supporting passage')).toHaveValue('Brin’s Blacksmithy');
 expect(serialize).not.toHaveBeenCalled();
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();expect(api.confirmConnectedPage).not.toHaveBeenCalled();
 localStorage.clear();
});


it('requires an explicit location choice and preserves distinct native Exchange identities',async()=>{
 vi.mocked(getNativeNamedClasses).mockResolvedValue(catalog([
  {nodeId:'ent:exchange',label:'Tower Salvage Exchange',kind:'location'},
  {nodeId:'ent:other-exchange',label:'The Tower Salvage Exchange',kind:'location'},
 ]));
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);
 fireEvent.click(screen.getByRole('button',{name:'＋ New page'}));await screen.findByLabelText('Page title');
 fireEvent.change(screen.getByLabelText('Page title'),{target:{value:'Tower Salvage Exchange'}});
 await screen.findByRole('option',{name:'Existing: Tower Salvage Exchange (ent:exchange)'});
 expect(screen.getByRole('option',{name:'Existing: The Tower Salvage Exchange (ent:other-exchange)'})).toBeInTheDocument();
 expect(screen.getByLabelText('Location')).toHaveValue('');expect(screen.getByRole('button',{name:'Create page'})).toBeDisabled();
 fireEvent.change(screen.getByLabelText('Location'),{target:{value:'ent:other-exchange'}});
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await waitFor(()=>expect(api.prepareConnectedPage).toHaveBeenCalledOnce());
 expect(vi.mocked(api.prepareConnectedPage).mock.calls[0][0]).toMatchObject({title:'Tower Salvage Exchange',place:{node_id:'ent:other-exchange',label:'The Tower Salvage Exchange'}});
});

it('matches secondary names while retaining the canonical location label',async()=>{
 const graph=catalog([{nodeId:'ent:forge',label:'Anvil',kind:'location'}]);
 graph.objects[0].names=['Brin’s Blacksmithy','Anvil'];
 vi.mocked(getNativeNamedClasses).mockResolvedValue(graph);
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);
 fireEvent.click(screen.getByRole('button',{name:'＋ New page'}));
 expect(await screen.findByRole('option',{name:'Existing: Anvil (ent:forge)'})).toBeInTheDocument();
 expect(screen.getByLabelText('Location')).toHaveValue('');
});

it.each(['partial','schema','world','revision','names','classes','campaign'])('does not silently create an identity from a %s catalogue',async invalid=>{
 const partial=catalog([{nodeId:'ent:brin',label:'Brin',kind:'character'}]);
 if(invalid==='partial')partial.completeness.status='partial';
 if(invalid==='names'||invalid==='classes')partial.objects[0][invalid]=[];
 if(invalid==='campaign')partial.scope.campaign_id='other';
 if(invalid==='schema')partial.schema='dmb_native_graph_objects_v1';
 if(invalid==='world')partial.scope.managed_world_id='another-world';
 if(invalid==='revision')partial.scope.revision_id='rev:other';
 vi.mocked(getNativeNamedClasses).mockResolvedValue(partial);
 render(<BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/>);
 fireEvent.click(screen.getByRole('button',{name:'＋ New page'}));
 expect(await screen.findByRole('alert')).toBeVisible();
 expect(screen.getByLabelText('Location')).toHaveValue('');
 fireEvent.change(screen.getByLabelText('Location'),{target:{value:'__new__'}});
 expect(screen.getByRole('button',{name:'Create page'})).toBeDisabled();
 fireEvent.submit(screen.getByRole('button',{name:'Create page'}).closest('form')!);
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();
});


it('hands writing to the destination after intentional source-component replacement and waits for durable acceptance',async()=>{
 let accepted:(()=>void)|undefined;
 const queued=vi.spyOn(workflow,'queueConnectedPageBuildOut').mockImplementation((_operation,onAccepted)=>{accepted=onAccepted;});
 let view:ReturnType<typeof render>;
 const select=vi.fn(async(_id:string,isCurrent?:()=>boolean,expected?:unknown)=>{
  expect(isCurrent?.()).toBe(true);
  expect(expected).toEqual({worldId:'elderwyld',revision:2,digest:'b'.repeat(64)});
  window.history.replaceState({},'', '/build?campaign=elderwyld&documentId='+page);
  view.unmount();
  return true;
 });
 view=render(<BuildConnectedPageControl selectDocument={select} refreshDocuments={vi.fn()}/>);await open();
 fireEvent.click(screen.getByRole('radio',{name:'Build out — let Buddy develop it'}));
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await waitFor(()=>expect(queued).toHaveBeenCalledOnce());
 expect(workflow.readConnectedPageRecovery('elderwyld',source)).not.toBeNull();
 accepted!();
 expect(workflow.readConnectedPageRecovery('elderwyld',source)).toBeNull();
 window.history.replaceState({},'', '/');
});


const plan='33333333-3333-4333-8333-333333333333';
const planSeed:ConnectedPageReviewSeed={...reviewSeed,ownerDocumentId:plan,origin:{...reviewSeed.origin,document_id:source},originalRequest:'Create Copper Workshop, then update the source page. Develop the workshop later.'};
function PlanReviewProbe(){const host=useConnectedPageReviewHost('elderwyld',plan);return <button disabled={!host} onClick={()=>host!.open(planSeed)}>Review Plan page proposal</button>;}
function PlanReview(){return <><ConnectedPageReviewControl surface="plan" worldId="elderwyld" documentId={plan}/><PlanReviewProbe/></>;}
async function openPlanReview(){
 fireEvent.click(screen.getByRole('button',{name:'Review Plan page proposal'}));
 await screen.findByRole('dialog',{name:'New page from selection'});
 await waitFor(()=>expect(screen.queryByText('Finding existing people and places…')).not.toBeInTheDocument());
 fireEvent.change(screen.getByLabelText('Location'),{target:{value:'__new__'}});
}
it('creates a reviewed Plan scaffold in place with the saved Edge origin, without Build activation or generation',async()=>{
 const queued=vi.spyOn(workflow,'queueConnectedPageBuildOut').mockImplementation(()=>{}),before=editor.getJSON();
 render(<><textarea aria-label="Unsent conversation" defaultValue="Keep my next thought"/><PlanReview/></>);
 await openPlanReview();expect(screen.queryByRole('radio')).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'＋ New page'})).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await screen.findByText('Page created. Your Plan is unchanged.');
 const request=vi.mocked(api.prepareConnectedPage).mock.calls[0][0];
 expect(request.origin).toEqual(planSeed.origin);expect(request.origin.document_id).not.toBe(plan);
 expect(request.mode).toBe('scaffold');expect(api.confirmConnectedPage).toHaveBeenCalledTimes(1);
 expect(workflow.readConnectedPageRecovery('elderwyld',plan)).toEqual(request);
 expect(workflow.readConnectedPageRecovery('elderwyld',source)).toBeNull();
 expect(screen.getByLabelText('Unsent conversation')).toHaveValue('Keep my next thought');
 expect(editor.getJSON()).toEqual(before);expect(queued).not.toHaveBeenCalled();expect(state.setPaneOpen).not.toHaveBeenCalled();
 expect(screen.getByRole('link',{name:'Open created page'})).toHaveAttribute('target','_blank');
 expect(screen.queryByRole('button',{name:'↻ Retry'})).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Done'}));
 expect(workflow.readConnectedPageRecovery('elderwyld',plan)).toBeNull();
 expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});
it('defaults an unmatched Plan proposal to a new location without an extra identity selection',async()=>{
 render(<PlanReview/>);
 fireEvent.click(await screen.findByRole('button',{name:'Review Plan page proposal'}));
 await waitFor(()=>expect(screen.getByRole('combobox',{name:'Location'})).toHaveValue('__new__'));
 expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled();
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();
});
it('restores a completed Plan operation after reload using only recovery reads',async()=>{
 const request:ConnectedPageIntent={operation_id:'44444444-4444-4444-8444-444444444444',world_id:'elderwyld',title:'Copper Workshop',origin:planSeed.origin,place:{node_id:null,label:'Copper Workshop',kind:'location'},person:null,relationships:[],mode:'scaffold',instructions:'Develop later'};
 workflow.retainConnectedPageRequest(request,plan);
 vi.mocked(api.recoverConnectedPage).mockResolvedValue(operation(request,'complete'));
 render(<PlanReview/>);await screen.findByRole('link',{name:'Open created page'});
 fireEvent.click(screen.getByRole('button',{name:'Resume page creation'}));await screen.findByText('Page created. Your Plan is unchanged.');
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();expect(api.confirmConnectedPage).not.toHaveBeenCalled();
 expect(workflow.readConnectedPageRecovery('elderwyld',plan)).toEqual(request);
 expect(screen.queryByRole('button',{name:'↻ Retry'})).not.toBeInTheDocument();
});
it('retains an edited Plan review across close/reload while a Build reader has a separate owner',async()=>{
 let view=render(<><PlanReview/><BuildConnectedPageControl selectDocument={vi.fn(async()=>true)} refreshDocuments={vi.fn()}/></>);
 await openPlanReview();fireEvent.change(screen.getByLabelText('Page title'),{target:{value:'The Old Bath House'}});
 fireEvent.click(screen.getByRole('button',{name:'Close new page'}));view.unmount();
 view=render(<PlanReview/>);fireEvent.click(await screen.findByRole('button',{name:'Resume page review'}));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Create page'})).toBeEnabled());
 expect(screen.getByLabelText('Page title')).toHaveValue('The Old Bath House');
 expect(api.prepareConnectedPage).not.toHaveBeenCalled();expect(api.confirmConnectedPage).not.toHaveBeenCalled();
});
it('does not confirm a late Plan prepare after the owning document departs',async()=>{
 let complete!:(value:ConnectedPageOperation)=>void;
 vi.mocked(api.prepareConnectedPage).mockImplementation(request=>new Promise(resolve=>{complete=resolve;}));
 const view=render(<PlanReview/>);await openPlanReview();fireEvent.click(screen.getByRole('button',{name:'Create page'}));
 await waitFor(()=>expect(api.prepareConnectedPage).toHaveBeenCalledTimes(1));
 const request=vi.mocked(api.prepareConnectedPage).mock.calls[0][0];
 view.rerender(<ConnectedPageReviewControl surface="plan" worldId="elderwyld" documentId={page}/>);
 await act(async()=>complete(operation(request)));
 expect(api.confirmConnectedPage).not.toHaveBeenCalled();
 expect(workflow.readConnectedPageRecovery('elderwyld',plan)).toEqual(request);
 expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

it('continues a confirmed Plan creation in Build after reload, retaining the original request without repeating creation',async()=>{
 window.history.replaceState({},'',`/plan?world=elderwyld&documentId=${plan}`);
 let view=render(<ConversationComposerDraftProvider><PlanReview/></ConversationComposerDraftProvider>);await openPlanReview();
 fireEvent.click(screen.getByRole('button',{name:'Create page'}));await screen.findByText('Page created. Your Plan is unchanged.');
 const request=vi.mocked(api.prepareConnectedPage).mock.calls[0][0];view.unmount();
 vi.mocked(api.recoverConnectedPage).mockResolvedValue(operation(request,'complete'));
 view=render(<ConversationComposerDraftProvider><PlanReview/></ConversationComposerDraftProvider>);
 vi.mocked(getNativeNamedClasses).mockClear();
 fireEvent.click(await screen.findByRole('button',{name:'Resume page creation'}));
 await screen.findByRole('option',{name:'Edge'});
 expect(getNativeNamedClasses).not.toHaveBeenCalled();
 fireEvent.change(screen.getByLabelText('Continue work on'),{target:{value:source}});
 fireEvent.click(screen.getByRole('button',{name:'Continue in Build'}));
 expect(window.location.pathname).toBe('/build');expect(new URLSearchParams(window.location.search).get('documentId')).toBe(source);
 const drafts=JSON.parse(sessionStorage.getItem(composerDraftStorageKey('elderwyld'))!).drafts;
 expect(drafts[`build:${source}`]).toContain(planSeed.originalRequest);expect(drafts[`build:${source}`]).toContain('do not recreate or develop it');
 expect(api.prepareConnectedPage).toHaveBeenCalledTimes(1);expect(api.confirmConnectedPage).toHaveBeenCalledTimes(1);
 expect(workflow.readConnectedPageRecovery('elderwyld',plan)).toEqual(request);
});

describe('Plan-to-Build continuation boundaries',()=>{
const world='elderwyld',plan='plan',source='edge';
const request='Build a page for The Old Bath House and add New and Old Bath House entries to Edge. Develop the Old Bath House later.';
const operation={phase:'complete',operation_id:'operation',intent:{world_id:world,title:'The Old Bath House',origin:{kind:'saved_page_excerpt',document_id:source}},page:{world_id:world,document_id:'bath'}} as ConnectedPageOperation;
function DraftProbe(){const {composerDrafts,setComposerDrafts}=useConversationComposerDrafts(world);return <><output data-testid="drafts">{JSON.stringify(composerDrafts)}</output><button onClick={()=>setComposerDrafts(d=>({...d,'plan:plan':'Keep my Plan thought','build:other':'Keep other Build thought'}))}>Seed drafts</button><button onClick={()=>setComposerDrafts(d=>({...d,'build:edge':'My existing Edge draft'}))}>Seed Edge draft</button></>;}
function mount(op=operation,originalRequest:string|undefined=request){return render(<ConversationComposerDraftProvider><DraftProbe/><PlanConnectedPageContinuation operation={op} worldId={world} ownerDocumentId={plan} originalRequest={originalRequest}/></ConversationComposerDraftProvider>);}
beforeEach(()=>{sessionStorage.clear();window.history.replaceState({},'',`/plan?world=${world}&documentId=${plan}`);vi.mocked(listWorkspaceDocuments).mockResolvedValue({records:[{document_id:source,world_id:world,title:'Edge',kind:'worldbuilding_source',status:'active'},{document_id:'bath',world_id:world,title:'The Old Bath House',kind:'worldbuilding_source',status:'active'},{document_id:'foreign',world_id:'other',title:'Foreign',kind:'worldbuilding_source',status:'active'}]} as any);});
async function chooseEdge(){await screen.findByRole('option',{name:'Edge'});fireEvent.change(screen.getByLabelText('Continue work on'),{target:{value:source}});}
afterEach(()=>{cleanup();vi.unstubAllGlobals();window.history.replaceState({},'','/');});
it('hands the remaining request to the author-selected Build composer without sending, overwriting drafts or revisiting creation',async()=>{
 const fetch=vi.fn();vi.stubGlobal('fetch',fetch);mount();fireEvent.click(screen.getByText('Seed drafts'));
 await chooseEdge();fireEvent.click(screen.getByRole('button',{name:'Continue in Build'}));
 expect(screen.queryByRole('option',{name:'Foreign'})).not.toBeInTheDocument();expect(screen.queryByRole('option',{name:'The Old Bath House'})).not.toBeInTheDocument();
 expect(window.location.pathname).toBe('/build');expect(new URLSearchParams(window.location.search).get('documentId')).toBe(source);
 const drafts=JSON.parse(screen.getByTestId('drafts').textContent!);expect(drafts['build:edge']).toContain(request);expect(drafts['build:edge']).toContain('do not recreate or develop it');expect(drafts['plan:plan']).toBe('Keep my Plan thought');expect(drafts['build:other']).toBe('Keep other Build thought');
 expect(JSON.parse(sessionStorage.getItem(composerDraftStorageKey(world))!).drafts).toEqual(drafts);expect(fetch).not.toHaveBeenCalled();
 cleanup();render(<ConversationComposerDraftProvider><DraftProbe/></ConversationComposerDraftProvider>);expect(JSON.parse(screen.getByTestId('drafts').textContent!)['build:edge']).toBe(drafts['build:edge']);
});
it('refuses a different unsent Build draft and preserves the Plan route',async()=>{
 mount();fireEvent.click(screen.getByText('Seed Edge draft'));await chooseEdge();fireEvent.click(screen.getByRole('button',{name:'Continue in Build'}));expect(screen.getByRole('alert')).toHaveTextContent('unsent message');expect(window.location.pathname).toBe('/plan');expect(JSON.parse(screen.getByTestId('drafts').textContent!)['build:edge']).toBe('My existing Edge draft');
});
it('refuses stale Plan navigation and unreadable draft recovery',async()=>{
 mount();window.history.replaceState({},'','/plan?world=other&documentId=plan');await chooseEdge();fireEvent.click(screen.getByRole('button',{name:'Continue in Build'}));expect(screen.getByRole('alert')).toHaveTextContent('destination changed');
 cleanup();window.history.replaceState({},'',`/plan?world=${world}&documentId=${plan}`);sessionStorage.setItem(composerDraftStorageKey(world),'unreadable');mount();await chooseEdge();fireEvent.click(screen.getByRole('button',{name:'Continue in Build'}));expect(screen.getByRole('alert')).toHaveTextContent('couldn’t be read');expect(sessionStorage.getItem(composerDraftStorageKey(world))).toBe('unreadable');expect(window.location.pathname).toBe('/plan');
});
it('loads pages when the original request hydrates and retries a failed page-list read',async()=>{
 vi.mocked(listWorkspaceDocuments).mockRejectedValueOnce(new Error('offline'));
 const view=mount(operation,'');expect(listWorkspaceDocuments).not.toHaveBeenCalled();
 view.rerender(<ConversationComposerDraftProvider><DraftProbe/><PlanConnectedPageContinuation operation={operation} worldId={world} ownerDocumentId={plan} originalRequest={request}/></ConversationComposerDraftProvider>);
 await screen.findByText('Build pages could not be loaded.');fireEvent.click(screen.getByRole('button',{name:'Retry Build pages'}));await chooseEdge();
 expect(listWorkspaceDocuments).toHaveBeenLastCalledWith({world_id:world,kind:'worldbuilding_source',status:'active'});expect(window.location.pathname).toBe('/plan');
});
it.each(['not-complete','foreign','missing-request'])('offers no continuation for %s',condition=>{
 const op=condition==='not-complete'?{...operation,phase:'prepared' as const}:condition==='foreign'?{...operation,page:{...operation.page!,world_id:'other'}}:operation;
 mount(op,condition==='missing-request'?'':request);expect(screen.queryByRole('button',{name:'Continue in Build'})).not.toBeInTheDocument();
});

});
