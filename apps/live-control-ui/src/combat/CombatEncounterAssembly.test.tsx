import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { act, cleanup } from '@testing-library/react';
import * as mechanicsApi from './combatApi';
import type { WorldMechanicsAssociation } from '../api/worldMechanicsTypes';
import type { AssociatedCombatMechanicsSnapshot as CombatMechanicsSnapshot } from './combatTypes';
import { beforeEach, afterEach, expect, it, vi } from 'vitest';
import * as api from '../api/liveApi';
import { ManualCombatSourcePicker } from './ManualCombatSourcePicker';
import {CombatPicker} from './CombatPicker';
import { CombatEncounterAssembly } from './CombatEncounterAssembly';
import type { WorldCreatureCatalog } from '../api/worldMechanicsTypes';
const world:WorldCreatureCatalog = {schema:'dmb_native_world_creatures_v1',managed_world_id:'elderwyld',native_world_id:'native-world',binding_version:2,revision_id:'revision-a',completeness:'complete',targets:[
  {managed_world_id:'elderwyld',native_world_id:'native-world',binding_version:2,graph_revision_id:'revision-a',node_id:'npc-a',label:'World Scout',kind:'npc',role:'',campaign_scope:null},
]};
beforeEach(() => {vi.spyOn(mechanicsApi,'listAcceptedCombatMechanics').mockResolvedValue({choices:[],nextOffset:null});vi.spyOn(api, 'listWorldMechanicsAssociations').mockResolvedValue([]);});
afterEach(() => {cleanup();vi.restoreAllMocks();});
function mount(disabled = false, remainingSlots = 100) {
  const onAdd = vi.fn();
  const view = render(<CombatEncounterAssembly worldId="elderwyld" disabled={disabled} remainingSlots={remainingSlots} onAdd={onAdd} />);
  fireEvent.click(screen.getByText('Configure before adding'));
  return {...view,onAdd};
}
it('adds independent ungrouped manual actors to the draft without fetching or inventing mechanics', async () => {
  const read=vi.spyOn(api,'listWorldCreatures');const {onAdd}=mount();
  await userEvent.type(screen.getByLabelText('Combatant name'),'Scout');
  fireEvent.change(screen.getByLabelText('Combatant copies'),{target:{value:'2'}});
  await userEvent.selectOptions(screen.getByLabelText('Combatant team'),'ally');
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  const [actors]=onAdd.mock.calls[0];
  expect(actors).toHaveLength(2);expect(actors[0].id).not.toBe(actors[1].id);
  expect(actors[0]).toMatchObject({name:'Scout 1',team:'ally',source:'manual',world_identity:null,ac:null,hp:null,max_hp:null,init:null});
  expect(onAdd).toHaveBeenCalledWith(actors);expect(read).not.toHaveBeenCalled();
});
it('requires explicit World selection, searches locally and stores exact identity without inferred mechanics', async () => {
  const read=vi.spyOn(api,'listWorldCreatures').mockResolvedValue(world);const {onAdd}=mount();
  await userEvent.click(screen.getByRole('checkbox',{name:'Include other World creatures'}));
  await screen.findByRole('button',{name:'World Scout npc · World · npc-a'});
  expect(screen.queryByRole('button',{name:'Scout Camp location'})).not.toBeInTheDocument();
  expect(screen.getByLabelText('Combatant name')).toHaveValue('');
  await userEvent.type(screen.getByLabelText('Search statblocks'),'Scout');
  await userEvent.click(screen.getByRole('button',{name:'World Scout npc · World · npc-a'}));
  await userEvent.type(screen.getByLabelText('Combatant HP'),'18');
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  expect(read).toHaveBeenCalledTimes(1);
  expect(onAdd.mock.calls[0][0][0]).toMatchObject({hp:18,max_hp:18,ac:null,source:'manual',world_identity:{
    managed_world_id:'elderwyld',native_world_id:'native-world',binding_version:2,graph_revision_id:'revision-a',node_id:'npc-a',label:'World Scout'}});
});
it('ignores a pending discovery from an unmounted World/encounter', async () => {
  let resolve!: (value: ManagedWorldGraphProjectionResponse)=>void;
  vi.spyOn(api,'listWorldCreatures').mockReturnValue(new Promise(r=>{resolve=r}));
  const {unmount}=mount();await userEvent.click(screen.getByRole('checkbox',{name:'Include other World creatures'}));unmount();
  mount();resolve(world);await waitFor(()=>expect(screen.queryByRole('button',{name:'World Scout npc · World · npc-a'})).not.toBeInTheDocument());
});
it('refuses a foreign projection and preserves manually entered name', async () => {
  vi.spyOn(api,'listWorldCreatures').mockRejectedValue(new TypeError('World identity could not be verified.'));
  mount();await userEvent.type(screen.getByLabelText('Combatant name'),'My PC');
  await userEvent.click(screen.getByRole('checkbox',{name:'Include other World creatures'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('World identity could not be verified');
  expect(screen.getByLabelText('Combatant name')).toHaveValue('My PC');
});
it('prevents assembly while the host is saving or replacing a draft', () => {
  mount(true);expect(screen.getByRole('checkbox',{name:'Include other World creatures'})).toBeDisabled();
  expect(screen.getByLabelText('Combatant name')).toBeDisabled();expect(screen.getByRole('button',{name:'Add'})).toBeDisabled();
});

it.each([
  ['Combatant initiative','1000','Initiative must be'], ['Combatant HP','1000000','HP must be'],
  ['Combatant AC','1000000','AC must be'], ['Combatant HP','-1','HP must be'],
  ['Combatant name','x'.repeat(160),'including any copy number'],
])('rejects inherited schema violations before draft append: %s', async (label,value,message) => {
  const {onAdd}=mount();fireEvent.change(screen.getByLabelText('Combatant name'),{target:{value:'Scout'}});
  if(label==='Combatant name') fireEvent.change(screen.getByLabelText('Combatant copies'),{target:{value:'2'}});
  fireEvent.change(screen.getByLabelText(label),{target:{value}});
  expect(screen.getByRole('button',{name:'Add'})).toBeDisabled();
  expect(screen.getByRole('status')).toHaveTextContent(message);expect(onAdd).not.toHaveBeenCalled();
});
it('keeps copies within the remaining owning draft capacity', () => {
  mount(false,1);fireEvent.change(screen.getByLabelText('Combatant name'),{target:{value:'Scout'}});
  fireEvent.change(screen.getByLabelText('Combatant copies'),{target:{value:'2'}});
  expect(screen.getByRole('button',{name:'Add'})).toBeDisabled();
  expect(screen.getByRole('status')).toHaveTextContent('between 1 and 1');
});
it('distinguishes same-name World identities by campaign and exact node', async () => {
  vi.spyOn(api,'listWorldCreatures').mockResolvedValue({...world,targets:[
    {...world.targets[0],campaign_scope:'campaign-one'},
    {...world.targets[0],campaign_scope:'campaign-two'},
  ]});
  vi.mocked(api.listWorldMechanicsAssociations).mockResolvedValue([associated]);
  const {onAdd}=mount();await userEvent.click(screen.getByRole('checkbox',{name:'Include other World creatures'}));
  await userEvent.click(await screen.findByRole('button',{name:'World Scout npc · campaign-two · npc-a'}));
  expect(screen.queryByRole('button',{name:'Load associated mechanics'})).toBeNull();
  expect(screen.getByRole('button',{name:'World Scout npc · campaign-one · npc-a'})).toHaveAttribute('aria-pressed','false');
  expect(screen.getByRole('button',{name:'World Scout npc · campaign-two · npc-a'})).toHaveAttribute('aria-pressed','true');
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  expect(onAdd.mock.calls[0][0][0].world_identity).toMatchObject({node_id:'npc-a',campaign_scope:'campaign-two'});
});


const associated = {association_id:'association-one',version:1,request:{target:{...world.targets[0],graph_revision_id:'earlier'}}} as WorldMechanicsAssociation;
it.each([1,2])('checks the manual picker binding %i independently of Graph revision', async binding_version => {
  vi.mocked(api.listWorldMechanicsAssociations).mockResolvedValue([associated]);
  vi.spyOn(api,'listWorldCreatures').mockResolvedValue({...world,binding_version,
    targets:[{...world.targets[0],binding_version}]});
  render(<ManualCombatSourcePicker worldId="elderwyld" disabled={false} onAdd={vi.fn()}/>);
  fireEvent.click(screen.getByText('Add from Graph'));
  await userEvent.click(screen.getByRole('button',{name:'Find World creatures'}));
  await userEvent.selectOptions(await screen.findByLabelText('World creature'),'World Scout');
  const preview = screen.getByRole('button',{name:'Preview exact source'});
  if (binding_version === 2) expect(preview).toBeEnabled();
  else expect(preview).toBeDisabled();
  expect(screen.getByRole('button',{name:'Add World Scout as identity only'})).toBeEnabled();
});

const mechanics = {association_id:'association-one',association_version:1,
  target:{managed_world_id:'elderwyld',native_world_id:'native-world',binding_version:2,graph_revision_id:'revision-a',node_id:'npc-a',label:'World Scout',kind:'npc',role:'',campaign_scope:null},
  resource:{definition:{identity:{name:'Saved Scout'}}},snapshot_digest:'sha256:verified'} as CombatMechanicsSnapshot;
async function selectAssociated() {
  vi.mocked(api.listWorldMechanicsAssociations).mockResolvedValue([associated]);
  vi.spyOn(api,'listWorldCreatures').mockResolvedValue(world);
  const mounted=mount();await userEvent.click(screen.getByRole('checkbox',{name:'Include other World creatures'}));
  await userEvent.click(await screen.findByRole('button',{name:'World Scout npc · World · npc-a'}));
  return mounted;
}
it('loads mechanics only explicitly and copies exact snapshots without inferring tracker stats',async()=>{
  const preview=vi.spyOn(mechanicsApi,'previewWorldCombatMechanics').mockResolvedValue(mechanics);
  const {onAdd}=await selectAssociated();expect(preview).not.toHaveBeenCalled();
  await userEvent.type(screen.getByLabelText('Search statblocks'),'Scout');
  await userEvent.click(screen.getByRole('button',{name:'Load associated mechanics'}));
  await screen.findByText('Exact saved mechanics loaded. You can edit AC and HP before adding.');
  fireEvent.change(screen.getByLabelText('Combatant copies'),{target:{value:'2'}});
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  const actors=onAdd.mock.calls[0][0];expect(actors).toHaveLength(2);
  expect(actors[0].id).not.toEqual(actors[1].id);
  expect(actors[0].mechanics_snapshot).toEqual(mechanics);expect(actors[1].mechanics_snapshot).toEqual(mechanics);
  expect(actors[0]).toMatchObject({ac:null,hp:null,max_hp:null,init:null,source:'manual'});
  expect(preview).toHaveBeenCalledTimes(1);expect(api.listWorldCreatures).toHaveBeenCalledTimes(1);
  expect(api.listWorldMechanicsAssociations).toHaveBeenCalledTimes(1);
});
it('removes loaded mechanics before adding a manual actor',async()=>{
  vi.spyOn(mechanicsApi,'previewWorldCombatMechanics').mockResolvedValue(mechanics);
  const {onAdd}=await selectAssociated();await userEvent.click(screen.getByRole('button',{name:'Load associated mechanics'}));
  await userEvent.click(await screen.findByRole('button',{name:'Remove loaded mechanics'}));
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  expect(onAdd.mock.calls[0][0][0].mechanics_snapshot).toBeNull();
});
it('discards a late mechanics preview after removing the selected identity',async()=>{
  let finish!:(snapshot:CombatMechanicsSnapshot)=>void;
  vi.spyOn(mechanicsApi,'previewWorldCombatMechanics').mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const {onAdd}=await selectAssociated();await userEvent.click(screen.getByRole('button',{name:'Load associated mechanics'}));
  expect(screen.getByRole('button',{name:'Add'})).toBeDisabled();
  await userEvent.click(screen.getByRole('button',{name:'Use name only'}));
  await act(async()=>finish(mechanics));expect(screen.queryByText('Exact saved mechanics loaded. You can edit AC and HP before adding.')).toBeNull();
  await userEvent.click(screen.getByRole('button',{name:'Add'}));expect(onAdd.mock.calls[0][0][0]).toMatchObject({world_identity:null,mechanics_snapshot:null});
});
it('discards a late preview on World or encounter unmount',async()=>{
  let finish!:(snapshot:CombatMechanicsSnapshot)=>void;
  vi.spyOn(mechanicsApi,'previewWorldCombatMechanics').mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const mounted=await selectAssociated();await userEvent.click(screen.getByRole('button',{name:'Load associated mechanics'}));
  mounted.unmount();mount();await act(async()=>finish(mechanics));
  expect(screen.queryByText('Exact saved mechanics loaded. You can edit AC and HP before adding.')).toBeNull();
});

const acceptedChoice = {draft_id:'draft-accepted',draft_version:2,name:'Saved Wolf'};
const directMechanics = {origin:'world_accepted_mechanics_v1',managed_world_id:'elderwyld',...acceptedChoice,
  resource:{definition:{identity:{name:'Saved Wolf'},defenses:{armor_classes:[{value:10},{default:true,value:14}]},vitality:{hit_points:{method:'formula',formula:{count:3,die:8,modifier:2}}}}},snapshot_digest:'sha256:verified'} as unknown as import('./combatTypes').AcceptedCombatMechanicsSnapshot;
it('searches saved statblocks by default and expands the same query only on request', async () => {
  const graph = vi.spyOn(api, 'listWorldCreatures').mockResolvedValue(world);
  vi.mocked(mechanicsApi.listAcceptedCombatMechanics).mockResolvedValue({choices:[
    {...acceptedChoice, name:'Scout', updated_at:'2026-12-17T12:00:00Z'},
    {...acceptedChoice, name:'Scout', draft_id:'second', updated_at:'2026-12-16T12:00:00Z'},
    {...acceptedChoice, draft_id:'wolf'},
  ], nextOffset:null});
  mount();
  const search = screen.getByRole('searchbox', {name:'Search statblocks'});
  await userEvent.type(search, '  ScOuT');
  const results = await screen.findAllByRole('button', {name:/Scout Statblock/});
  expect(results).toHaveLength(2);
  expect(results[0].textContent).not.toEqual(results[1].textContent);
  expect(screen.queryByText('Saved Wolf')).toBeNull();
  expect(graph).not.toHaveBeenCalled();
  const toggle = screen.getByRole('checkbox', {name:'Include other World creatures'});
  await userEvent.click(toggle);
  await screen.findByText('World Scout');
  await userEvent.type(search, 's');
  expect(screen.queryByText('World Scout')).toBeNull();
  expect(screen.getByText('No matching statblocks.')).toBeVisible();
  await userEvent.clear(search);
  await userEvent.click(toggle);
  expect(screen.queryByText('World Scout')).toBeNull();
  expect(screen.getByText('Saved Wolf')).toBeVisible();
  expect(graph).toHaveBeenCalledTimes(1);
});

it('selects accepted mechanics without World discovery and adds independent copies',async()=>{
  const graph=vi.spyOn(api,'listWorldCreatures');
  vi.spyOn(mechanicsApi,'listAcceptedCombatMechanics').mockResolvedValue({choices:[acceptedChoice],nextOffset:null});
  const preview=vi.spyOn(mechanicsApi,'previewAcceptedCombatMechanics').mockResolvedValue(directMechanics);
  const {onAdd}=mount();expect(preview).not.toHaveBeenCalled();

  await userEvent.click(await screen.findByRole('button',{name:'Saved Wolf Statblock'}));
  await screen.findByText('Exact saved mechanics loaded. You can edit AC and HP before adding.');
  expect(screen.getByLabelText('Combatant AC')).toHaveValue(14);
  expect(screen.getByLabelText('Combatant HP')).toHaveValue(15);
  fireEvent.change(screen.getByLabelText('Combatant AC'),{target:{value:'17'}});
  fireEvent.change(screen.getByLabelText('Combatant copies'),{target:{value:'2'}});
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  const actors=onAdd.mock.calls[0][0];expect(actors).toHaveLength(2);
  expect(actors[0].id).not.toBe(actors[1].id);
  expect(actors[0]).toMatchObject({world_identity:null,mechanics_snapshot:directMechanics,hp:15,max_hp:15,ac:17});
  expect(actors[1].mechanics_snapshot).toEqual(directMechanics);expect(graph).not.toHaveBeenCalled();
  expect(preview).toHaveBeenCalledWith('elderwyld',{draft_id:'draft-accepted',draft_version:2});
  preview.mockResolvedValueOnce({...directMechanics,resource:{definition:{
    identity:{name:'Saved Wolf'},defenses:{armor_classes:[{value:12}]},
    vitality:{hit_points:{method:'fixed',fixed_value:28}},
  }}} as unknown as typeof directMechanics);
  await userEvent.click(screen.getByRole('button',{name:'Saved Wolf Statblock'}));
  await screen.findByText('Exact saved mechanics loaded. You can edit AC and HP before adding.');
  expect(screen.getByLabelText('Combatant AC')).toHaveValue(12);
  expect(screen.getByLabelText('Combatant HP')).toHaveValue(28);
});
it('replaces a selected World creature only after verifying a saved statblock', async () => {
  vi.mocked(mechanicsApi.listAcceptedCombatMechanics).mockResolvedValue({choices:[acceptedChoice],nextOffset:null});
  vi.spyOn(mechanicsApi,'previewAcceptedCombatMechanics')
    .mockResolvedValueOnce({...directMechanics,draft_version:3}).mockResolvedValueOnce(directMechanics);
  const {onAdd} = await selectAssociated();
  const wolf = await screen.findByRole('button',{name:'Saved Wolf Statblock'});
  await userEvent.click(wolf);
  expect(await screen.findByRole('alert')).toHaveTextContent('did not match');
  expect(screen.getByRole('button',{name:'Load associated mechanics'})).toBeEnabled();
  expect(screen.getByLabelText('Combatant name')).toHaveValue('World Scout');
  await userEvent.click(wolf);
  await screen.findByDisplayValue('Saved Wolf');
  expect(screen.queryByRole('button',{name:'Load associated mechanics'})).toBeNull();
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  expect(onAdd.mock.calls[0][0][0]).toMatchObject({world_identity:null,mechanics_snapshot:directMechanics});
});

it('rejects foreign or stale direct previews without changing entered name',async()=>{
  vi.spyOn(mechanicsApi,'listAcceptedCombatMechanics').mockResolvedValue({choices:[acceptedChoice],nextOffset:null});
  vi.spyOn(mechanicsApi,'previewAcceptedCombatMechanics').mockResolvedValue({...directMechanics,draft_version:3});
  const {onAdd}=mount();fireEvent.change(screen.getByLabelText('Combatant name'),{target:{value:'My PC'}});

  await userEvent.click(await screen.findByRole('button',{name:'Saved Wolf Statblock'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('did not match');
  expect(screen.getByLabelText('Combatant name')).toHaveValue('My PC');
  await userEvent.click(screen.getByRole('button',{name:'Add'}));
  expect(onAdd.mock.calls[0][0][0].mechanics_snapshot).toBeNull();
});
it('ignores direct preview after unmount and searches beyond the first page automatically',async()=>{
  const list=vi.spyOn(mechanicsApi,'listAcceptedCombatMechanics').mockResolvedValueOnce({choices:[],nextOffset:20})
    .mockResolvedValueOnce({choices:[acceptedChoice],nextOffset:null});
  let finish!:(snapshot:import('./combatTypes').AcceptedCombatMechanicsSnapshot)=>void;
  vi.spyOn(mechanicsApi,'previewAcceptedCombatMechanics').mockReturnValue(new Promise(resolve=>{finish=resolve}));
  const mounted=mount();
  await waitFor(()=>expect(list).toHaveBeenLastCalledWith('elderwyld',20,100));
  await userEvent.click(await screen.findByRole('button',{name:'Saved Wolf Statblock'}));
  expect(screen.getByRole('button',{name:'Add'})).toBeDisabled();
  mounted.unmount();mount();await act(async()=>finish(directMechanics));
  expect(screen.queryByText('Exact saved mechanics loaded. You can edit AC and HP before adding.')).toBeNull();
});

it('ignores the old World read when a host changes its World without unmounting',async()=>{
  let finish!:(value:WorldCreatureCatalog)=>void;
  vi.spyOn(api,'listWorldCreatures').mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const mounted=mount();await userEvent.click(screen.getByRole('checkbox',{name:'Include other World creatures'}));
  mounted.rerender(<CombatEncounterAssembly worldId="another-world" disabled={false} remainingSlots={100} onAdd={mounted.onAdd}/>);
  fireEvent.click(screen.getByText('Configure before adding'));
  await act(async()=>finish(world));
  expect(screen.queryByRole('list',{name:'World creatures'})).toBeNull();
  expect(screen.getByRole('checkbox',{name:'Include other World creatures'})).toBeEnabled();
});

it('loads the linked variant only on request and adds its exact snapshot', async () => {
  const variant = {worldId:'elderwyld', conversationId:'conversation', turnId:'turn', reviewId:'review'};
  const selection = {conversation_id:'conversation', turn_id:'turn', review_id:'review'};
  const snapshot = {
    origin:'conversation_variant_mechanics_v1', managed_world_id:'elderwyld', ...selection,
    resource:{definition:{identity:{name:'Saved variant'}}},
  } as unknown as import('./combatTypes').ConversationVariantCombatSnapshot;
  const preview = vi.spyOn(mechanicsApi, 'previewConversationVariantMechanics').mockResolvedValue(snapshot);
  const onAdd = vi.fn();
  render(<CombatEncounterAssembly worldId="elderwyld" variant={variant}
    disabled={false} remainingSlots={10} onAdd={onAdd}/>);
  expect(preview).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Configure before adding'));
  await userEvent.click(screen.getByRole('button', {name:'Load saved statblock variant'}));
  await screen.findByDisplayValue('Saved variant');
  await userEvent.click(screen.getByRole('button', {name:'Add'}));
  expect(preview).toHaveBeenCalledExactlyOnceWith('elderwyld', selection);
  expect(onAdd.mock.calls[0][0][0]).toMatchObject({world_identity:null, mechanics_snapshot:snapshot});
});

async function openManualPicker(view = world) {
  const read = vi.spyOn(api, 'listWorldCreatures').mockResolvedValue(view);
  const onAdd = vi.fn();
  const rendered = render(<ManualCombatSourcePicker worldId="elderwyld" disabled={false} onAdd={onAdd}/>);
  fireEvent.click(screen.getByText('Add from Graph'));
  await userEvent.click(screen.getByRole('button', {name:'Find World creatures'}));
  return {...rendered, read, onAdd, select: await screen.findByLabelText('World creature')};
}

it('drops hidden manual choices without resurrecting them when the filter clears', async () => {
  const {select} = await openManualPicker();
  await userEvent.selectOptions(select, 'World Scout');
  const filter = screen.getByLabelText('Filter creatures');
  await userEvent.type(filter, 'SCOUT');
  expect(screen.getByText('Add World Scout as identity only')).toBeEnabled();
  await userEvent.type(filter, 's');
  expect(screen.queryByText(/Add World Scout/)).toBeNull();
  await userEvent.clear(filter);
  expect(select).toHaveValue('');
});

it('discards the previous manual catalog on failed refresh and World changes', async () => {
  const {read, rerender, onAdd} = await openManualPicker();
  read.mockRejectedValueOnce(new Error('Refresh failed'));
  await userEvent.click(screen.getByText('Find World creatures'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Refresh failed');
  expect(screen.queryByLabelText('World creature')).toBeNull();
  await userEvent.click(screen.getByText('Find World creatures'));
  await screen.findByLabelText('World creature');
  rerender(<ManualCombatSourcePicker worldId="another" disabled={false} onAdd={onAdd}/>);
  expect(screen.queryByLabelText('World creature')).toBeNull();
});

it('distinguishes manual creatures with the same label and node across campaigns', async () => {
  const second = {...world.targets[0], campaign_scope:'World'};
  const {select, onAdd} = await openManualPicker({...world, targets:[...world.targets, second]});
  expect(screen.getByRole('option', {name:'World Scout · npc · World · npc-a'})).toBeInTheDocument();
  await userEvent.selectOptions(select, 'World Scout · npc · Campaign World · npc-a');
  await userEvent.click(screen.getByText('Add World Scout as identity only'));
  expect(onAdd).toHaveBeenCalledWith(second, null);
});

it('keeps a pending manual preview attached to the visible choice and clears it when hidden', async () => {
  vi.mocked(api.listWorldMechanicsAssociations).mockResolvedValue([associated]);
  let finish!: (value: CombatMechanicsSnapshot) => void;
  vi.spyOn(mechanicsApi, 'previewWorldCombatMechanics').mockReturnValue(new Promise(resolve => { finish = resolve; }));
  const {select} = await openManualPicker();
  await userEvent.selectOptions(select, 'World Scout');
  await userEvent.click(screen.getByText('Preview exact source'));
  const filter = screen.getByLabelText('Filter creatures');
  expect(filter).toBeDisabled();
  await act(async () => finish(mechanics));
  expect(screen.getByText('Add World Scout with exact source')).toBeEnabled();
  await userEvent.type(filter, 'xyz');
  await userEvent.clear(filter);
  await userEvent.selectOptions(select, 'World Scout');
  expect(screen.getByText('Add World Scout as identity only')).toBeEnabled();
});

it.each([[null,30],[0,0],[17,17]])("adds an independent PC with printed current HP %s",async(current,hp)=>{
  const players=await import("../players/api");
  const {fromFields}=await import("../players/importSheet");
  const sheet={...fromFields([]),name:"Scout",level:5,ac:16,max_hp:30,current_hp:current,initiative:3};
  const op=crypto.randomUUID();
  vi.spyOn(players,"roster").mockResolvedValue({native_world_id:"space",binding_version:1,
    graph_revision:"revision",can_create:true,characters:[],sheets:[{
      sheet,operation_id:op,revision:2,pc_id:"pc1",created_at:"today",digest:"test"}]});
  const onAdd=vi.fn();
  render(<CombatPicker entities={[]} worldId="elderwyld" disabled={false} remainingSlots={5} onAdd={onAdd}/>);
  const add=await screen.findByRole('button',{name:'Add Scout'});
  expect(onAdd).not.toHaveBeenCalled();
  await userEvent.click(add);
  expect(onAdd).toHaveBeenCalledWith([expect.objectContaining({team:"pc",name:"Scout",ac:16,hp,max_hp:30,init:null,
    player_sheet:expect.objectContaining({pc_id:"pc1",revision:2,initiative_bonus:3,operation_id:op})})]);
});

it("requires a fresh choice when the Players handoff is no longer current",async()=>{
  const players=await import("../players/api");
  const {fromFields}=await import("../players/importSheet");
  const op=crypto.randomUUID();
  vi.spyOn(players,"roster").mockResolvedValue({native_world_id:"space",binding_version:1,
    graph_revision:"revision",can_create:true,characters:[],sheets:[{
      sheet:{...fromFields([]),name:"Scout",level:6},operation_id:op,revision:3,pc_id:"pc1",created_at:"today",digest:"test"}]});
  const previous=location.href;
  try {
    history.replaceState(null,"","/combat?world=elderwyld&playerSheet="+crypto.randomUUID());
    const onAdd=vi.fn();
    render(<CombatPicker entities={[]} worldId="elderwyld" disabled={false} remainingSlots={5} onAdd={onAdd}/>);
    await screen.findByText(/That sheet has changed/);
    expect(screen.queryByText("Add player to draft")).toBeNull();
    expect(onAdd).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("button",{name:"Add Scout"}));
    expect(onAdd.mock.calls[0][0][0].player_sheet.revision).toBe(3);
  } finally { history.replaceState(null,"",previous); }
});

async function quickPicker() {
  sessionStorage.clear();
  const players=await import('../players/api');
  const {fromFields}=await import('../players/importSheet');
  vi.spyOn(players,'roster').mockResolvedValue({native_world_id:'space',binding_version:1,
    graph_revision:'revision',can_create:true,characters:[],sheets:['Mira','Rook'].map(name=>({
      sheet:{...fromFields([]),name,level:4},operation_id:name,revision:3,pc_id:name,created_at:'today',digest:'test'}))});
  vi.spyOn(api,'listWorldCreatures').mockResolvedValue(world);
  vi.mocked(mechanicsApi.listAcceptedCombatMechanics).mockResolvedValue({choices:[acceptedChoice],nextOffset:null});
  vi.spyOn(mechanicsApi,'previewAcceptedCombatMechanics').mockResolvedValue(directMechanics);
  const add=vi.fn();
  const props={worldId:'elderwyld',disabled:false,remainingSlots:8,onAdd:add};
  const view=render(<CombatPicker entities={[]} {...props}/>);
  await screen.findByRole('button',{name:'Add Mira'});
  return {add,view,props};
}

it('adds only missing party members, even after an actor is renamed',async()=>{
  const {add,view,props}=await quickPicker();
  await userEvent.click(screen.getByRole('button',{name:'Add Mira'}));
  view.rerender(<CombatPicker entities={[{...add.mock.calls[0][0][0],name:'Alias'}]} {...props}/>);
  expect(screen.getByText('In roster')).toBeVisible();
  await userEvent.click(screen.getByText('Add party +'));
  expect(add.mock.calls[1][0]).toEqual([expect.objectContaining({name:'Rook',team:'pc'})]);
});

it('adds independent copies with saved stats and keeps search focused for a custom addition',async()=>{
  const {add}=await quickPicker();
  const input=screen.getByLabelText('Search combatants');
  expect(input).toHaveFocus();
  fireEvent.change(screen.getByLabelText('Copies of Saved Wolf'),{target:{value:'3'}});
  await userEvent.click(screen.getByRole('button',{name:'Add Saved Wolf'}));
  const rows=add.mock.calls[0][0];
  expect(rows).toHaveLength(3);
  expect(rows[2]).toMatchObject({name:'Saved Wolf 3',ac:14,hp:15,max_hp:15,mechanics_snapshot:directMechanics});
  expect(rows[0].id).not.toBe(rows[1].id);
  expect(input).toHaveFocus();
  await userEvent.type(input,'Imp{Enter}');
  expect(add.mock.calls[1][0][0]).toMatchObject({name:'Imp',team:'enemy',mechanics_snapshot:null});
});

it('requires the matched linked mechanics and never falls back to an unlinked actor on failure',async()=>{
  vi.mocked(api.listWorldMechanicsAssociations).mockResolvedValue([{association_id:'a',version:1,request:{target:world.targets[0]}} as WorldMechanicsAssociation]);
  const preview=vi.spyOn(mechanicsApi,'previewWorldCombatMechanics').mockRejectedValueOnce(Error('Unavailable'))
    .mockResolvedValue({...mechanics,association_id:'a',association_version:1,target:world.targets[0]});
  const {add}=await quickPicker();
  const button=await screen.findByRole('button',{name:'Add World Scout'});
  await userEvent.click(button);
  expect(await screen.findByRole('alert')).toHaveTextContent('Unavailable');
  expect(add).not.toHaveBeenCalled();
  await userEvent.click(button);
  expect(preview).toHaveBeenCalledTimes(2);
  expect(add.mock.calls[0][0][0]).toMatchObject({world_identity:world.targets[0],mechanics_snapshot:{association_id:'a'}});
});

it('keeps quantity through preview and validates keyboard copies',async()=>{
  const inspection=await import('./CombatMechanicsInspection');
  vi.spyOn(inspection,'CombatSavedStatblock').mockReturnValue(<span>Wolf sheet</span>);
  const {add}=await quickPicker();
  const search=screen.getByLabelText('Search combatants');
  fireEvent.change(search,{target:{value:'Saved Wolf'}});
  const count=screen.getAllByLabelText('Copies of Saved Wolf').at(-1)!;
  fireEvent.change(count,{target:{value:'21'}});
  fireEvent.keyDown(search,{key:'Enter'});
  expect(add).not.toHaveBeenCalled();
  fireEvent.change(count,{target:{value:'3'}});
  await userEvent.click(screen.getByRole('button',{name:'View sheet for Saved Wolf'}));
  await userEvent.click(await screen.findByText('← Back to results'));
  fireEvent.keyDown(screen.getByLabelText('Search combatants'),{key:'Enter'});
  await waitFor(()=>expect(add).toHaveBeenCalledOnce());
  expect(add.mock.calls[0][0]).toHaveLength(3);
});

it('never guesses a custom actor while sources are incomplete', async()=>{
  const players=await import('../players/api');
  vi.spyOn(players,'roster').mockRejectedValue(Error('Unavailable'));
  let finish!:(v:WorldCreatureCatalog)=>void;
  vi.spyOn(api,'listWorldCreatures').mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const onAdd=vi.fn();
  render(<CombatPicker entities={[]} worldId="elderwyld" disabled={false} remainingSlots={8} onAdd={onAdd}/>);
  await screen.findByText(/Could not load players/);
  await userEvent.type(screen.getByLabelText('Search combatants'),'World Scout{Enter}');
  expect(onAdd).not.toHaveBeenCalled();
  await act(async()=>finish(world));
  await userEvent.click(await screen.findByRole('button',{name:'Add World Scout'}));
  expect(onAdd.mock.calls[0][0][0].world_identity).toEqual(world.targets[0]);
});
