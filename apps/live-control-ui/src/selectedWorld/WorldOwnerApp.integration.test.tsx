import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {useEffect,useMemo,type ComponentProps} from 'react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {App} from '../App';
import {SurfaceWorldPicker} from "../shared/SurfaceWorldPicker";
import * as api from '../api/liveApi';
import * as combatApi from '../combat/combatApi';
import {WorldPlanConversationRegistration,useWorldAgentConversationState,useWorldRegistrations} from '../agentInteraction/WorldAgentConversation';
import {useSelectedWorld} from './SelectedWorldContext';
import {composerDraftStorageKey} from '../agentInteraction/conversationComposerDrafts';
import * as library from '../api/conversationLibraryApi';
import type {WorldPlanAgentConversationProps} from '../planSurface/components/WorldPlanAgentConversation';

const owner=vi.hoisted(()=>({mounts:[] as string[],unmounts:[] as string[],capture:vi.fn(),save:vi.fn(),last:null as WorldPlanAgentConversationProps|null}));
vi.mock('../planSurface/components/WorldPlanAgentConversation',()=>{throw new Error('Legacy controller requested by a personal World')});
vi.mock('../agentInteraction/WorldConversationSession',async original=>{
 const real=await original<typeof import('../agentInteraction/WorldConversationSession')>();
 return {...real,WorldConversationSession:(props:ComponentProps<typeof real.WorldConversationSession>)=>{
  const {world,workspace}=props;
  const registrations=useWorldRegistrations();
  expect(useWorldAgentConversationState()).toBeNull();
  owner.last=registrations?.plan?.value??null;
  useEffect(()=>{owner.mounts.push(world);return()=>{owner.unmounts.push(world)}},[world]);
  return <section data-testid="world-controller" data-world={world}
    data-document={workspace.adventure?.documentId??''} data-bridge={String(Boolean(workspace.adventure?.bridge))}>
    <real.WorldConversationSession {...props}/>
  </section>;
 }};
});
vi.mock('../planSurface/PlanSurfacePage',()=>({PlanWorkspace:()=>{
 const world=useSelectedWorld();const worldId=world.kind==='managed'?world.worldId:'';
 const doc=new URLSearchParams(window.location.search).get('documentId')??'doc-A';
 const props=useMemo<WorldPlanAgentConversationProps>(()=>({worldId,worldName:worldId,documentId:doc,surfaceInstanceId:doc,revision:1,
  editBridge:{capture:owner.capture,apply:vi.fn()},onSavePlan:owner.save,savePlanEnabled:true,draftGeneration:0,selectionGeneration:0,savedDirty:false,pageReady:true,saveInFlight:false}),[worldId,doc]);
 if (!worldId) return <SurfaceWorldPicker surface="plan" />;
 return <main data-testid="plan-page"><WorldPlanConversationRegistration {...props}/><button onClick={owner.capture}>Edit {doc}</button></main>;
}}));
vi.mock('../playSurface/PlaySurfacePage',()=>({RunWorkspace:()=> <main data-testid="play-page">Play route</main>}));
vi.mock('../buildSurface/BuildSurfacePage',()=>({BuildSurfacePage:()=> <main data-testid="build-page">Build route</main>}));
vi.mock('../agentInteraction/AgentInteractionChrome',()=>({AgentInteractionChrome:()=> <div data-testid="agent-chrome"/>}));
vi.mock('../planSurface/projection/LegacyProjectionHostAdapter',()=>({LegacyProjectionHostAdapter:()=> <div data-testid="projections"/>}));

const worlds=['A','B'].map(id=>({schema_version:'dmb_world_container_record_v1' as const,world_id:id,name:id,source_root_relpath:`corpus/${id}`,created_at:'2026-01-01'}));
function record(id:string,world='A'){return {schema_version:'dmb_world_owned_plan_record_v2',scope_mode:'world',document_id:id,title:id,world_id:world,campaign_id:null,kind:'plan',status:'active',content_status:'committed',revision:1} as never}
function deferred<T>(){let resolve!:(value:T)=>void;let reject!:(reason:unknown)=>void;const promise=new Promise<T>((r,j)=>{resolve=r;reject=j});return{promise,resolve,reject}}
function navigate(url:string){act(()=>{window.history.pushState({},'',url);window.dispatchEvent(new PopStateEvent('popstate'))})}
async function openPlanBuddy(){
 await screen.findByTestId('plan-page',{}, {timeout:3000});
 if(!screen.queryByRole('textbox',{name:'Message DungeonBuddy'}))
  fireEvent.click(await screen.findByRole('button',{name:'Open conversation'}));
 await screen.findByRole('textbox',{name:'Message DungeonBuddy'});
}
async function start(url='/plan?world=A&documentId=doc-A'){
 window.history.replaceState({},'',url);const view=render(<App/>);
 await openPlanBuddy();
 return view;
}
beforeEach(()=>{
 localStorage.clear();sessionStorage.clear();owner.mounts=[];owner.unmounts=[];owner.capture.mockReset();
 vi.spyOn(library,'openConversation').mockImplementation(async world=>({
  schema:'dmb_active_conversation_messages_v5',world_id:world,conversation_state:'absent',conversation_id:null,
  active_conversation_id:null,pointer_revision:0,messages:[],next_before_sequence:null,
 }));
 vi.spyOn(api,'listWorldContainers').mockResolvedValue({schema_version:'dmb_world_container_registry_v1',records:worlds});
 vi.spyOn(api,'getWorkspaceDocumentAny').mockImplementation(async id=>record(id));
 vi.spyOn(api,"getSourceSessions").mockResolvedValue([]);
});
afterEach(()=>{cleanup();vi.restoreAllMocks();localStorage.clear();sessionStorage.clear()});

it('retains the actual App World controller and draft across Plan→Play→Plan and view/hash changes',async()=>{
 const reads=vi.spyOn(Storage.prototype,'getItem');
 await start();const node=screen.getByTestId('world-controller');fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:'Keep this unsent'}});
 navigate('/adventure?world=A&documentId=doc-A&view=cards#second');expect(screen.getByTestId('world-controller')).toBe(node);
 const center=screen.getByTestId('app-chrome-center');
 navigate('/adventure?world=A&mode=run');await screen.findByTestId('play-page');expect(screen.getByTestId('world-controller')).toBe(node);
 expect(screen.getByTestId('app-chrome-center')).toBe(center);
 navigate('/plan?world=A&documentId=doc-A');expect(screen.getByText(/Verifying page selection/)).toBeVisible();await screen.findByTestId('plan-page');
 expect(screen.getByTestId('app-chrome-center')).toBe(center);
 expect(screen.getByTestId('world-controller')).toBe(node);expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toHaveValue('Keep this unsent');
 expect(reads).not.toHaveBeenCalledWith(composerDraftStorageKey("A"));
 expect(reads).toHaveBeenCalledWith(composerDraftStorageKey(JSON.stringify(["local","A"])));
 expect(owner.mounts).toEqual(['A']);expect(api.listWorldContainers).toHaveBeenCalledTimes(2);expect(api.getWorkspaceDocumentAny).toHaveBeenCalledTimes(2);
});
it('keeps Adventure in Run when the navbar switches Worlds and clears the old Run selection', async () => {
 window.history.replaceState({}, '', '/adventure?world=A&run=old-run&mode=run');
 render(<App />);
 await screen.findByTestId('play-page');
 fireEvent.click(await screen.findByRole('button', { name: 'Switch World: A' }));
 fireEvent.click(await screen.findByRole('button', { name: 'B', exact: true }));
 await screen.findByRole('button', { name: 'Switch World: B' });
 expect(window.location.pathname + window.location.search).toBe('/adventure?world=B&mode=run');
 expect(await screen.findByTestId('play-page')).toBeInTheDocument();
 expect(screen.queryByTestId('plan-page')).not.toBeInTheDocument();
});

it('keeps private memory during delayed same-World page admission but retires every old page action and bridge',async()=>{
 await start();const node=screen.getByTestId('world-controller');fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:'Frozen draft'}});
 const gate=deferred<Awaited<ReturnType<typeof api.getWorkspaceDocumentAny>>>();vi.mocked(api.getWorkspaceDocumentAny).mockReturnValueOnce(gate.promise);
 navigate('/plan?world=A&documentId=doc-next');
 expect(screen.getByText(/Verifying page selection/)).toBeVisible();expect(screen.getByTestId('world-controller')).toBe(node);expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toBeEnabled();expect(node).toHaveAttribute('data-bridge','false');
 for(const id of ['plan-page','agent-chrome','tools','projections'])expect(screen.queryByTestId(id)).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Edit doc-A'})).not.toBeInTheDocument();expect(owner.capture).not.toHaveBeenCalled();
 expect(owner.last).toBeNull();expect(owner.save).not.toHaveBeenCalled();
 await act(async()=>gate.resolve(record('doc-next')));await screen.findByTestId('plan-page');
 expect(screen.getByTestId('world-controller')).toBe(node);expect(node).toHaveAttribute('data-document','doc-next');expect(node).toHaveAttribute('data-bridge','true');
 expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toHaveValue('');
 navigate('/plan?world=A&documentId=doc-A');
 await screen.findByTestId('plan-page');
 expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toHaveValue('Frozen draft');
 expect(api.getWorkspaceDocumentAny).toHaveBeenCalledTimes(3);expect(api.listWorldContainers).toHaveBeenCalledTimes(3);
});
it('removes private old-World ownership immediately while a different World is being verified',async()=>{
 await start();const node=screen.getByTestId('world-controller');fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:'A private'}});
 const gate=deferred<Awaited<ReturnType<typeof api.listWorldContainers>>>();vi.mocked(api.listWorldContainers).mockReturnValueOnce(gate.promise);
 navigate('/plan?world=B');expect(screen.queryByTestId('world-controller')).not.toBeInTheDocument();expect(node).not.toBeInTheDocument();expect(screen.getByText(/Verifying World/)).toBeVisible();
 await act(async()=>gate.resolve({schema_version:'dmb_world_container_registry_v1',records:worlds}));await openPlanBuddy();
 expect(screen.getByTestId('world-controller')).toHaveAttribute('data-world','B');expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toHaveValue('');
 expect(owner.unmounts).toContain('A');
});
it('rejects a mismatched page while keeping its independently verified World conversation',async()=>{
 await start();const node=screen.getByTestId('world-controller');
 vi.mocked(api.getWorkspaceDocumentAny).mockResolvedValueOnce(record('wrong','B'));
 navigate('/plan?world=A&documentId=wrong');await screen.findByRole('alert');
 expect(screen.getByTestId('world-controller')).toBe(node);expect(screen.queryByTestId('plan-page')).not.toBeInTheDocument();
 expect(node).toHaveAttribute('data-bridge','false');
 expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toBeEnabled();
 vi.mocked(api.getWorkspaceDocumentAny).mockResolvedValueOnce(record('wrong','A'));
 fireEvent.click(screen.getByRole('button',{name:'Retry selection'}));await openPlanBuddy();
 expect(screen.getByTestId('world-controller')).toBe(node);expect(screen.getByTestId('world-controller')).toHaveAttribute('data-document','wrong');
});
it.each(['resolve','reject'] as const)('ignores an abandoned document %s after returning to the accepted selector',async settlement=>{
 await start();const node=screen.getByTestId('world-controller');const gate=deferred<Awaited<ReturnType<typeof api.getWorkspaceDocumentAny>>>();vi.mocked(api.getWorkspaceDocumentAny).mockReturnValueOnce(gate.promise);
 navigate('/plan?world=A&documentId=abandoned');navigate('/plan?world=A&documentId=doc-A');await screen.findByTestId('plan-page');
 await act(async()=>{if(settlement==='resolve')gate.resolve(record('abandoned','B'));else gate.reject(new Error('late metadata failure'))});
 expect(screen.queryByRole('alert')).not.toBeInTheDocument();expect(screen.getByTestId('world-controller')).toBe(node);expect(node).toHaveAttribute('data-document','doc-A');
 // Each explicit selector starts World and document verification together.
 const reads=vi.mocked(api.listWorldContainers).mock.calls;
 expect(reads).toHaveLength(3);
 expect(reads[1]?.[0]?.aborted).toBe(true);
 expect(reads[2]?.[0]?.aborted).toBe(false);
});
it('can retain a server-verified inferred document World when navbar navigation names that same World explicitly',async()=>{
 await start('/plan?documentId=doc-A');const node=screen.getByTestId('world-controller');
 fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:'Inferred but verified'}});
 navigate('/play?world=A');await screen.findByTestId('play-page');expect(screen.getByTestId('world-controller')).toBe(node);
 navigate('/plan?world=A&documentId=doc-A');await screen.findByTestId('plan-page');
 expect(screen.getByTestId('world-controller')).toBe(node);expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toHaveValue('Inferred but verified');
});

it('never retains the previous private owner for an unknown requested World',async()=>{
 await start();navigate('/plan?world=unknown');
 expect(screen.queryByTestId('world-controller')).not.toBeInTheDocument();
 await screen.findByRole('alert');expect(screen.queryByTestId('world-controller')).not.toBeInTheDocument();expect(screen.queryByTestId('plan-page')).not.toBeInTheDocument();
});

it('boots native Combat through the actual App with a verified World and no automatic write',async()=>{
 const list=vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([]);
 const create=vi.spyOn(combatApi,'createWorldCombatEncounter');const save=vi.spyOn(combatApi,'saveWorldCombatEncounter');
 const manualCreate=vi.spyOn(combatApi,'createManualCombatEncounter');const manualSave=vi.spyOn(combatApi,'saveManualCombatEncounter');
 window.history.replaceState({},'','/combat?world=A');render(<App/>);
 expect(await screen.findByRole('main',{name:'Combat encounters'})).toBeInTheDocument();
 expect(await screen.findByText(/No encounters yet/)).toBeInTheDocument();
 expect(list).toHaveBeenCalledExactlyOnceWith('A');expect(create).not.toHaveBeenCalled();expect(save).not.toHaveBeenCalled();
 expect(manualCreate).not.toHaveBeenCalled();expect(manualSave).not.toHaveBeenCalled();
 expect(screen.queryByRole('button',{name:'Tools'})).not.toBeInTheDocument();
 expect(screen.queryByRole('heading',{name:'Command Board'})).not.toBeInTheDocument();
});
it('retains World dialogue across Plan→native Combat→Plan while suspending its Plan edit bridge',async()=>{
 vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([]);
 await start();const controller=screen.getByTestId('world-controller');
 fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:'Unsent planning thought'}});
 navigate('/combat?world=A');await screen.findByRole('main',{name:'Combat encounters'});
 expect(screen.getByTestId('world-controller')).toBe(controller);expect(owner.last).toBeNull();
 expect(screen.queryByRole('button',{name:'Edit doc-A'})).not.toBeInTheDocument();
 navigate('/plan?world=A&documentId=doc-A');await screen.findByTestId('plan-page');
 expect(screen.getByTestId('world-controller')).toBe(controller);
 expect(screen.getByRole('textbox',{name:'Message DungeonBuddy'})).toHaveValue('Unsent planning thought');
});


it.each([null,'longmont-c2'])('admits a Page by its exact owning World with campaign tag %s',async campaign_id=>{
 vi.mocked(api.getWorkspaceDocumentAny).mockResolvedValue({...record('page'),schema_version:'dmb_workspace_document_record_v1',kind:'worldbuilding_source',campaign_id,world_id:'A'} as never);
 window.history.replaceState({},'','/build?world=A&documentId=page');render(<App/>);
 await screen.findByTestId('build-page');expect(screen.queryByRole('alert')).not.toBeInTheDocument();
 navigate('/build?world=B&documentId=page');await screen.findByRole('alert');expect(screen.queryByTestId('build-page')).not.toBeInTheDocument();
});

it("loads the catalog for the picker and again for World admission", async () => {
  window.history.replaceState({}, "", "/plan");
  render(<App />);

  const choice = await screen.findByRole("link", { name: /A Open Adventures/ });
  expect(api.listWorldContainers).toHaveBeenCalledTimes(1);

  fireEvent.click(choice);
  await openPlanBuddy();
  await waitFor(() => expect(screen.getByTestId("world-controller")).toHaveAttribute("data-world", "A"));
  expect(api.listWorldContainers).toHaveBeenCalledTimes(2);
});
