import {ArmorProvider} from "./DerivedArmor";
import {fromFields} from '../players/importSheet';
import {useState} from 'react';
import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {afterEach, expect, it, vi} from 'vitest';
import fixture from '../../../../tests/fixtures/statblocks/v1/exact-revision-response.json';
import type {CombatEncounterDraft, CombatEntity, CombatMechanicsSnapshot} from './combatTypes';
import {CombatRosterWorkspace, type CombatProjectionControl} from './CombatRosterWorkspace';
import * as combatApi from './combatApi';

afterEach(() => {cleanup(); vi.restoreAllMocks();});
function draft(): CombatEncounterDraft {
  return {schema:'dmb_combat_encounter_draft_v1',title:'Bridge',round:1,
    active_turn_entity_id:null,round_start_entity_id:null,queue_model:'circular_barrel_v1',groups:[],provenance:[],
    entities:[{id:'brute',name:'Bridge brute',defeated:false,mechanics_snapshot:{resource:structuredClone(fixture)} as unknown as CombatMechanicsSnapshot}] as CombatEntity[]};
}
function Row({entity, projection}: {entity:CombatEntity;projection:CombatProjectionControl}) {
  const [damage,setDamage] = useState('1');
  return <tr><td colSpan={9}>
    <input aria-label="Staged damage" value={damage} onChange={event=>setDamage(event.target.value)}/>
    <button type="button" aria-pressed={projection.selected} onClick={event=>projection.open(event.currentTarget)}>Project {entity.name}</button>
  </td></tr>;
}
const row=(entity:CombatEntity,projection:CombatProjectionControl)=><Row key={entity.id} entity={entity} projection={projection}/>;
function board(value:CombatEncounterDraft,key='world:prepared') {
  return <CombatRosterWorkspace key={key} draft={value} renderRow={row}/>;
}

it('keeps the exact source beside stable editable rows without fetching latest mechanics', async()=>{
  const fetch=vi.spyOn(globalThis,'fetch').mockRejectedValue(new Error('No provider'));
  render(board(draft()));
  const input=screen.getByRole('textbox',{name:'Staged damage'});
  await userEvent.clear(input);await userEvent.type(input,'7');
  const trigger=screen.getByRole('button',{name:'Project Bridge brute'});
  await userEvent.click(trigger);
  const panel=screen.getByRole('complementary',{name:'Projected statblock for Bridge brute'});
  expect(panel).toHaveFocus();
  expect(await within(panel).findByRole('heading',{name:'Ironhide Brute'})).toBeInTheDocument();
  expect(within(panel).getByText('68 (8d10+24)')).toBeInTheDocument();
  expect(input).toBe(screen.getByRole('textbox',{name:'Staged damage'}));
  await userEvent.clear(input);await userEvent.type(input,'9');
  await userEvent.click(within(panel).getByRole('button',{name:'Close projected statblock'}));
  expect(trigger).toHaveFocus();expect(input).toHaveValue('9');
  expect(screen.queryByRole('complementary')).toBeNull();expect(fetch).not.toHaveBeenCalled();
});

it('resolves explicit source replacement from the selected actor rather than a stale copied snapshot',async()=>{
  const initial=draft();const view=render(board(initial));
  await userEvent.click(screen.getByRole('button',{name:'Project Bridge brute'}));
  expect(await screen.findByRole('heading',{name:'Ironhide Brute'})).toBeInTheDocument();
  const replacement=structuredClone(initial);replacement.entities[0].mechanics_snapshot!.resource.definition.identity.name='Accepted replacement';
  const resource = replacement.entities[0].mechanics_snapshot!.resource;
  resource.definition_digest = 'sha256:' + 'a'.repeat(64);
  resource.definition.rule_elements[0].section = 'reaction';
  view.rerender(board(replacement));
  expect(await screen.findByRole('button', {name:'Reactions'})).toBeVisible();
  expect(screen.queryByRole('button', {name:'Actions'})).toBeNull();
  expect(await screen.findByRole('heading',{name:'Accepted replacement'})).toBeInTheDocument();
  expect(screen.queryByRole('heading',{name:'Ironhide Brute'})).toBeNull();
});

it('keeps roster focus when Save returns an equivalent statblock snapshot', async () => {
  const initial = draft();
  const view = render(board(initial));
  await userEvent.click(screen.getByRole('button', {name: 'Project Bridge brute'}));
  const input = screen.getByRole('textbox', {name: 'Staged damage'});
  await userEvent.click(input);
  view.rerender(board(structuredClone(initial)));
  expect(input).toHaveFocus();
  expect(screen.getByRole('complementary')).toBeVisible();
});

it('projects the exact registered corpus text independently of turn and tracker edits', async () => {
  const value = draft();
  const sourceId = 'artifact:worldbuilding:the-registered-source';
  const sha = 'a'.repeat(64);
  Object.assign(value.entities[0], {
    source: 'imported', mechanics_snapshot: null,
    statblock_artifact_id: sourceId, corpus_fingerprint: sha,
  });
  const request = vi.spyOn(combatApi, 'getWorldCombatCorpusSheet').mockResolvedValue('# Original sheet\n\nRecorded abilities');
  const props = {renderRow: row, corpusScope: {worldId: 'elderwyld', encounterId: 'bridge'}};
  const view = render(<CombatRosterWorkspace draft={value} {...props}/>);
  const trigger = screen.getByRole('button', {name: 'Project Bridge brute'});
  await userEvent.click(trigger);
  const panel = screen.getByRole('complementary');
  expect(await within(panel).findByRole('heading', {name: 'Original sheet'})).toBeVisible();
  expect(request).toHaveBeenCalledWith('elderwyld', 'bridge', 'brute', sourceId, sha, expect.any(AbortSignal));

  view.rerender(<CombatRosterWorkspace draft={{...value, round: 2}} {...props}/>);
  expect(within(panel).getByText('Recorded abilities')).toBeVisible();
  expect(request).toHaveBeenCalledTimes(1);
  await userEvent.click(within(panel).getByRole('button', {name: 'Close projected statblock'}));
  expect(trigger).toHaveFocus();
});

it('retires a removed or sourceless selection and does not revive it when an ID returns',async()=>{
  const initial=draft();const view=render(board(initial));
  await userEvent.click(screen.getByRole('button',{name:'Project Bridge brute'}));
  view.rerender(board({...initial,entities:[]}));expect(screen.queryByRole('complementary')).toBeNull();
  view.rerender(board(initial));expect(screen.queryByRole('complementary')).toBeNull();
  await userEvent.click(screen.getByRole('button',{name:'Project Bridge brute'}));
  view.rerender(board({...initial,entities:[{...initial.entities[0],mechanics_snapshot:null}]}));
  expect(screen.queryByRole('complementary')).toBeNull();
  view.rerender(board(initial));expect(screen.queryByRole('complementary')).toBeNull();
});

it('keeps defeated source access but clears selection when the full encounter scope changes',async()=>{
  const initial=draft();initial.entities[0].defeated=true;const view=render(board(initial));
  await userEvent.click(screen.getByRole('button',{name:'Project Bridge brute'}));
  expect(screen.getByRole('complementary')).toBeInTheDocument();
  view.rerender(board(initial,'other-world:run:scene'));
  expect(screen.queryByRole('complementary')).toBeNull();
  expect(screen.getByRole('button',{name:'Project Bridge brute'})).toHaveAttribute('aria-pressed','false');
});

it('always shows previously grouped actors and returns focus to their sheet button',async()=>{
  const initial=draft();initial.groups=[{group_key:'guards',label:'Guards',statblock_path:null,member_ids:['brute'],collapsed:false}];
  const view=render(board(initial));await userEvent.click(screen.getByRole('button',{name:'Project Bridge brute'}));
  view.rerender(board({...initial,groups:[{...initial.groups[0],collapsed:true}]}));
  expect(screen.getByRole('complementary')).toBeInTheDocument();
  expect(screen.queryByRole('button',{name:/Guards/})).toBeNull();
  const trigger=screen.getByRole('button',{name:'Project Bridge brute'});
  expect(trigger).toBeVisible();
  await userEvent.click(screen.getByRole('button',{name:'Close projected statblock'}));
  expect(trigger).toHaveFocus();
});

it('moves the selected source into a modal and restores roster focus on cancel', async () => {
  const nativeDialog = HTMLDialogElement.prototype;
  const showModal = Object.getOwnPropertyDescriptor(nativeDialog, 'showModal');
  const close = Object.getOwnPropertyDescriptor(nativeDialog, 'close');
  Object.defineProperties(nativeDialog, {
    showModal: {configurable: true, value(this: HTMLDialogElement) { this.open = true; }},
    close: {configurable: true, value(this: HTMLDialogElement) { this.open = false; }},
  });
  try {
    render(board(draft()));
    const trigger = screen.getByRole('button', {name: 'Project Bridge brute'});
    await userEvent.click(trigger);
    await userEvent.click(await screen.findByRole('button', {name:'Actions'}));
    await userEvent.click(screen.getByRole('button', {name: 'Open as modal'}));
    const modal = screen.getByRole('dialog', {name: 'Projected statblock for Bridge brute'});
    expect(await within(modal).findByRole('heading', {name: 'Ironhide Brute'})).toBeVisible();
    expect(await within(modal).findByRole('button',{name:'Actions', current:'location'})).toBeVisible();
    await userEvent.click(within(modal).getByRole('button', {name: 'Dock statblock'}));
    expect(screen.getByRole('complementary')).toHaveFocus();
    await userEvent.click(screen.getByRole('button', {name: 'Open as modal'}));
    const reopened = screen.getByRole('dialog');
    fireEvent(reopened, new Event('cancel', {cancelable: true}));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(trigger).toHaveFocus();
  } finally {
    if (showModal) Object.defineProperty(nativeDialog, 'showModal', showModal);
    else Reflect.deleteProperty(nativeDialog, 'showModal');
    if (close) Object.defineProperty(nativeDialog, 'close', close);
    else Reflect.deleteProperty(nativeDialog, 'close');
  }
});

it('navigates only available cards and remembers the selected section per actor across projections', async () => {
  const value = draft();
  const first = value.entities[0];
  value.entities.push({...structuredClone(first), id:'other', name:'Other'});
  const rules = first.mechanics_snapshot!.resource.definition.rule_elements;
  rules.push({...rules[0], key:'roar', name:'Roar', section:'legendary_action'});
  render(board(value));
  const click = async (name:string) => userEvent.click(await screen.findByRole('button', {name}));
  await click('Project Bridge brute');
  await click('Legendary');
  const current = async (name:string) => expect(await screen.findByRole('button', {name, current:'location'})).toBeInTheDocument();
  await current('Legendary');
  await click('Project Other');
  await current('Overview');
  expect(screen.queryByRole('button', {name:'Legendary'})).toBeNull();
  await click('Actions');
  await current('Actions');
  await click('Project Bridge brute');
  await current('Legendary');
  await click('Overview');
  await current('Overview');
});

it('restores an overview-only sheet without action cards', async () => {
  const value = draft();
  value.entities[0].mechanics_snapshot!.resource.definition.rule_elements = [];
  render(board(value));
  const open = async () => {
    await userEvent.click(screen.getByRole('button', {name:'Project Bridge brute'}));
    await screen.findByRole('heading', {name:'Ironhide Brute'});
    return screen.getByRole('complementary');
  };
  const panel = await open();
  panel.scrollTop = 123;
  fireEvent.scroll(panel);
  await userEvent.click(screen.getByRole('button', {name:'Close projected statblock'}));
  expect((await open()).scrollTop).toBe(123);
});

import * as players from '../players/api';
it('offers the document control for a PC and refuses another operation',async()=>{
  const value=draft();
  const actor=value.entities[0];
  actor.mechanics_snapshot=null;
  actor.player_sheet={native_world_id:'n',pc_id:'p',revision:2,operation_id:'op',initiative_bonus:null};
  vi.spyOn(players,'roster').mockResolvedValue({native_world_id:'n',sheets:[
    {pc_id:'p',revision:2,operation_id:'other'}
  ]} as players.Catalog);
  render(<CombatRosterWorkspace playerWorld="w" draft={value} renderRow={(entity,p)=>p.available?row(entity,p):null}/>);
  fireEvent.click(screen.getByText('Project Bridge brute'));
  expect(await screen.findByText(/Pinned sheet unavailable/)).toBeTruthy();
  fireEvent.click(screen.getByRole('button',{name:'Close projected statblock'}));
  expect(screen.queryByRole('complementary')).toBeNull();
});

function openPlayer(historical=false,unread=false){
  const value=draft();
  const actor=value.entities[0];
  actor.mechanics_snapshot=null;
  actor.player_sheet={native_world_id:'n',pc_id:'p',revision:2,operation_id:'op',initiative_bonus:null};
  const record={pc_id:'p',revision:2,operation_id:'op',digest:'digest',
    sheet:{...fromFields([]),name:'Scout',level:2,inventory:'Old rope'},created_at:'2026-01-01'};
  const newer={...record,revision:3,operation_id:'new',sheet:{...record.sheet,name:'Later name'}};
  vi.spyOn(players,'roster').mockResolvedValue({native_world_id:'n',binding_version:4,
    sheets:historical?[newer,record]:[record]} as players.Catalog);
  vi.spyOn(players,'companion').mockResolvedValue(null);
  const reading=vi.spyOn(players,'readCharacter').mockResolvedValue(unread?null:{base:'base',exceptions:[],reading:{
    evidence:{spans:[],source:{managed_world:'w',native_world:'n',pc:'p',revision:2,sha256:'digest'}},
    interpretation:{version:'v',review:'accepted',links:[],unresolved:[],
      entries:[{id:'feature',label:'Quick recovery',roles:['feature'],refs:[],facts:[]}]},
    view:{groups:[{id:'g',label:'Training',layout:'list',entries:['feature']}]}
  }});
  render(<CombatRosterWorkspace playerWorld="w" draft={value} renderRow={row}/>);
  fireEvent.click(screen.getByText('Project Bridge brute'));
  return reading;
}

it('opens the shared features and saves a reviewed inventory light from the pinned Combat document',async()=>{
  const view={items:[{key:'graph:item',name:'Glowing mushrooms',state:'possessed',available:true,
    history:[],reviews:[]}],campaign:'c',campaigns:['c'],graph_revision:'graph',expected:0,can_review:true};
  const inventory=vi.spyOn(players,'api').mockImplementation(async()=>Response.json(view));
  const reading=openPlayer();
  expect(await screen.findByText('Quick recovery')).toBeVisible();
  expect(screen.queryByText('Accept reading')).toBeNull();
  expect(reading).toHaveBeenCalledTimes(1);
  expect(reading.mock.calls[0][3]).toBe(false);
  expect(inventory).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText('Inventory'));
  fireEvent.click(await screen.findByText('Glowing mushrooms'));
  expect(inventory.mock.calls[0][0]).toBe('w');
  expect(inventory.mock.calls[0][1]).toContain('pc_id=p&revision=2&native_world_id=n&binding_version=4');
  fireEvent.click(screen.getByText('Update item'));
  const choose=(label:string,value:string)=>fireEvent.change(screen.getByLabelText(label),{target:{value}});
  choose('Session','5');
  choose('State','carried');
  expect(screen.queryByText('Light source')).toBeNull();
  fireEvent.click(screen.getByText('+ Add property'));
  fireEvent.click(screen.getByText('Emits light'));
  choose('Radius in feet','5');
  choose('Intensity','dim');
  choose('Exposure','exposed');
  choose('Origin','ordinary');
  choose('Evidence or GM ruling','Test only');
  fireEvent.click(screen.getByText('Save observation'));
  expect(await screen.findByText('Observation saved.')).toBeVisible();
  const [world,path,options]=inventory.mock.calls[1];
  expect([world,path,options?.method]).toEqual(['w','/inventory','POST']);
  expect(JSON.parse(String(options?.body))).toMatchObject({pc_id:'p',revision:2,binding_version:4,
    campaign:'c',key:'graph:item',graph_revision:'graph',observation:{session:5,state:'carried',
      light:{feet:5,band:'dim',exposure:'exposed',magical:false}}});
});

it('keeps a historical sheet on its exact inventory with no live reads or edits',async()=>{
  const inventory=vi.spyOn(players,'api');
  openPlayer(true);
  await screen.findByText('Quick recovery');
  fireEvent.click(screen.getByText('Inventory'));
  expect(screen.getByText('Old rope')).toBeVisible();
  expect(screen.getByText(/Sheet v2 · Read only/)).toBeVisible();
  expect(screen.queryByText('Later name')).toBeNull();
  expect(screen.queryByText('+ Item')).toBeNull();
  expect(inventory).not.toHaveBeenCalled();
});

it('does not stage, accept or offer actions when the Combat sheet has no saved reading',async()=>{
  vi.spyOn(players,'original').mockRejectedValue(Error('No original PDF'));
  const offers=vi.spyOn(players,'stagedOffer');
  const reading=openPlayer(false,true);
  expect(await screen.findByText(/Review this revision in Players/)).toBeVisible();
  expect(reading).toHaveBeenCalledTimes(1);
  expect(reading.mock.calls[0][3]).toBe(false);
  expect(screen.queryByText('Accept reading')).toBeNull();
  expect(offers).not.toHaveBeenCalled();
  expect(players.companion).not.toHaveBeenCalled();
  expect(screen.getByText('Inventory')).toBeVisible();
  expect(players.original).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Actions & features'));
  expect(await screen.findByText('Retry actions')).toBeVisible();
  expect(players.original).toHaveBeenCalledTimes(1);
});

it('pins one copy of identity, sheet stats and window controls above the Combat reader',async()=>{
  openPlayer();
  await screen.findByText('Quick recovery');
  const nav=within(screen.getByRole('navigation',{name:'Character sheet'}));
  expect(nav.getByRole('heading',{name:'Scout'})).toBeVisible();
  expect(screen.getAllByText('Scout')).toHaveLength(1);
  expect(nav.getByRole('group',{name:'Sheet v2 statistics'})).toHaveTextContent('Max HP');
  expect(nav.getByRole('button',{name:'Open as modal'}).querySelector('svg')).toBeTruthy();
  expect(nav.getByRole('button',{name:'Close projected statblock'}).querySelector('svg')).toBeTruthy();
  expect(screen.queryByText(/tracker edits stay separate/)).toBeNull();
});

it('follows turns both ways while open, including unlinked rows, without stealing focus',async()=>{
  const value=draft();
  value.active_turn_entity_id='brute';
  value.entities.push({...structuredClone(value.entities[0]),id:'scout',name:'Scout'},
    {...value.entities[0],id:'foe',name:'Foe',hp:8,ac:13,mechanics_snapshot:null});
  const turn=(id:string)=>board({...value,active_turn_entity_id:id});
  const view=render(turn('brute'));
  view.rerender(turn('scout'));
  expect(screen.queryByRole('complementary')).toBeNull();
  await userEvent.click(screen.getByText('Project Bridge brute'));
  const name=()=>screen.getByRole('complementary').getAttribute('aria-label');
  view.rerender(turn('scout'));
  expect(name()).toContain('Bridge brute');
  const focus=screen.getByText('Project Scout');
  focus.focus();
  view.rerender(turn('foe'));
  expect(name()).toContain('Foe');
  expect(screen.getByText(/AC 13 · HP 8 · No sheet linked/)).toBeVisible();
  expect(focus).toHaveFocus();
  view.rerender(turn('scout'));
  expect(name()).toContain('Scout');
  await userEvent.click(screen.getByText('Project Bridge brute'));
  expect(name()).toContain('Bridge brute');
  view.rerender(turn('foe'));
  expect(name()).toContain('Foe');
  await userEvent.click(screen.getByRole('button',{name:'Close projected statblock'}));
  view.rerender(turn('brute'));
  expect(screen.queryByRole('complementary')).toBeNull();
});

it('follows effective AC on a turn without a sheet and hides it during edits',async()=>{
  const value=draft();
  value.entities.push({...value.entities[0],id:'foe',name:'Foe',hp:8,ac:12,mechanics_snapshot:null});
  value.effects={active:[{id:'ward',target_ids:['foe'],roll_grant:{armor:'elapsed'}}]} as unknown as CombatEncounterDraft['effects'];
  const response={status:'armor',projections:{foe:{recorded:12,effective:17,applied:[]}}};
  vi.spyOn(combatApi,'castDecision').mockResolvedValue(response as unknown as Awaited<ReturnType<typeof combatApi.castDecision>>);
  const page=(id:string,dirty:boolean)=><ArmorProvider world="w" id="enc" revision={3} draft={value} dirty={dirty}>
    {board({...value,active_turn_entity_id:id})}
  </ArmorProvider>;
  const view=render(page('brute',false));
  await userEvent.click(screen.getByText('Project Bridge brute'));
  view.rerender(page('foe',false));
  expect(await screen.findByText(/AC 17 · HP 8/)).toBeVisible();
  view.rerender(page('foe',true));
  expect(screen.getByText(/AC … · HP 8/)).toBeVisible();
});

it("warms active pins in turn order, joins pending reads and drops old pins on replacement",async()=>{
  const value=draft();
  value.entities=["first","now","next","last","out"].map(id=>({...value.entities[0],id,name:id,
    mechanics_snapshot:null,defeated:id==="out",
    player_sheet:{native_world_id:"n",pc_id:id,operation_id:id,revision:1,initiative_bonus:null}}));
  value.active_turn_entity_id="now";
  const pending=new Map<string,()=>void>();
  const request=vi.spyOn(players,"roster").mockImplementation((_,id)=>new Promise(resolve=>{
    pending.set(id!,()=>resolve({native_world_id:"n",binding_version:2,sheets:[{
      pc_id:id,operation_id:id,revision:1,sheet:{...fromFields([]),name:id+" paper",level:1}
    }]} as players.Catalog));
  }));
  vi.spyOn(players,"readCharacter").mockResolvedValue(null);
  const board=()=> <CombatRosterWorkspace playerWorld="w" casting={{key:"1"} as import("./AttackCast").Casting}
    draft={{...value}} renderRow={row}/>;
  const {rerender}=render(board());
  await vi.waitFor(()=>expect([...pending.keys()]).toEqual(["now","next"]));
  fireEvent.click(screen.getByText("Project next"));
  pending.get("next")!();
  expect(await screen.findByText("next paper")).toBeVisible();
  pending.get("now")!();
  await vi.waitFor(()=>expect([...pending.keys()]).toEqual(["now","next","last","first"]));
  fireEvent.click(screen.getByText("Project now"));
  expect(screen.getByText("now paper")).toBeVisible();
  fireEvent.click(screen.getByText("Project next"));
  expect(screen.getByText("next paper")).toBeVisible();
  expect(request).toHaveBeenCalledTimes(4);
  const scores=screen.getByText("Ability scores");
  fireEvent.click(scores);
  scores.focus();
  value.entities.push({...value.entities[0],id:"arrival",player_sheet:null});
  rerender(board());
  expect(screen.getByText("Ability scores")).toBe(scores);
  expect(scores).toHaveFocus();
  expect(scores.closest("details")).not.toHaveAttribute("open");
  expect(request).toHaveBeenCalledTimes(4);
  value.entities[2].player_sheet!.operation_id="different";
  rerender(board());
  expect(screen.queryByText("next paper")).toBeNull();
  expect(screen.getByText(/Opening player sheet/)).toBeVisible();
});

it("keeps corpus text across switches and retries a rejected load",async()=>{
  const value=draft();
  value.entities.push({...value.entities[0],id:"other",name:"Other"});
  Object.assign(value.entities[0],{source:"imported",mechanics_snapshot:null,
    statblock_artifact_id:"artifact:worldbuilding:brute",corpus_fingerprint:"a".repeat(64)});
  const request=vi.spyOn(combatApi,"getWorldCombatCorpusSheet").mockRejectedValueOnce(Error("offline"))
    .mockResolvedValue("# Brute sheet");
  render(<CombatRosterWorkspace draft={value} renderRow={row} corpusScope={{worldId:"w",encounterId:"e"}}/>);
  const inspect=(name:string)=>fireEvent.click(screen.getByText("Project "+name));
  inspect("Bridge brute");
  await screen.findByText(/offline/);
  inspect("Other");inspect("Bridge brute");
  await screen.findByText("Brute sheet");
  inspect("Other");inspect("Bridge brute");
  expect(screen.getByText("Brute sheet")).toBeVisible();
  expect(request).toHaveBeenCalledTimes(2);
});

import {EncounterInventory} from "../players/Inventory";
import {waitFor} from "@testing-library/react";
import type {Casting} from "./AttackCast";
import type {CombatEncounterRecord} from "./combatTypes";

it("paints a prepared sheet and actions synchronously without another request, gated by saved turn",async()=>{
  const value=draft();
  const actor=value.entities[0];
  Object.assign(actor,{hp:15,mechanics_snapshot:null,player_sheet:{native_world_id:"n",pc_id:"p",revision:2,operation_id:"op",initiative_bonus:null}});
  const record={pc_id:"p",revision:2,operation_id:"op",digest:"digest",
    sheet:{...fromFields([]),name:"Scout",level:2,inventory:"Old rope",spellcasting:"Light"},created_at:"2026-01-01"};
  const paper=vi.spyOn(players,"roster").mockResolvedValue({native_world_id:"n",binding_version:4,sheets:[record]} as players.Catalog);
  const reading=vi.spyOn(players,"readCharacter").mockResolvedValue(null);
  const gear=vi.spyOn(combatApi,"readEncounterInventory").mockImplementation(async saved=>({
    encounter_id:"e",revision:saved.revision,campaign:"c",session:3,items:[],campaigns:[],expected:1,graph_revision:"g",can_review:false,
  }));
  const directions=vi.fn().mockResolvedValue({status:"directions",grants:[],abilities:[],
    economy:{balances:[{label:"Action",key:"action",left:1}],active:true,rulings:[],locked:[]}});
  const page=(revision:number,pending=false)=><EncounterInventory.Provider value={{saved:{
    world_id:"w",encounter_id:"e",revision,draft:value,placement:{campaign:"c",session:3}
  } as CombatEncounterRecord}}>
    <CombatRosterWorkspace draft={value} playerWorld="w" turnPending={pending} renderRow={row}
      casting={{key:String(revision),directions,allowances:async()=>{throw Error()}} as unknown as Casting}/>
  </EncounterInventory.Provider>;
  const {rerender}=render(page(1));
  await waitFor(()=>expect(gear).toHaveBeenCalledTimes(1));
  const open=()=>fireEvent.click(screen.getByText("Project Bridge brute"));
  for(let i=0;i<2;i++){
    open();
    expect(screen.getByText("Scout")).toBeVisible();
    expect(screen.getByRole("button",{name:"Action ready"})).toBeVisible();
    expect(screen.queryByText(/Checking equipment|Opening player|Loading spells/)).toBeNull();
    fireEvent.click(screen.getByRole("button",{name:"Close projected statblock"}));
  }
  expect([paper,reading,directions,gear].map(fn=>fn.mock.calls.length)).toEqual([1,1,1,1]);
  open();
  fireEvent.click(screen.getByRole("button",{name:"Action ready"}));
  const field=screen.getByPlaceholderText("Ability or reason");
  fireEvent.change(field,{target:{value:"Defending the bridge"}});
  fireEvent(document,new Event("visibilitychange"));
  expect(field).toHaveFocus();
  expect(field).toHaveValue("Defending the bridge");
  fireEvent.click(screen.getByRole("button",{name:"Cancel ruling"}));
  await waitFor(()=>expect(gear).toHaveBeenCalledTimes(2));
  fireEvent.click(screen.getByRole("button",{name:"Close projected statblock"}));
  rerender(page(1,true));
  open();
  expect(screen.getByText("Scout")).toBeVisible();
  expect(screen.queryByRole("button",{name:"Action ready"})).toBeNull();
  expect(gear).toHaveBeenCalledTimes(2);
  const spell=screen.getByRole("button",{name:"Light"});
  fireEvent.click(spell);
  spell.focus();
  directions.mockResolvedValue({status:"directions",grants:[],economy:{
    balances:[{label:"Action",key:"action",left:0}],active:true,rulings:[],locked:[]}});
  rerender(page(2));
  await screen.findByRole("button",{name:"Action spent"});
  expect(spell).toHaveFocus();
  expect(spell).toHaveAttribute("aria-expanded","true");
  expect(gear).toHaveBeenCalledTimes(3);
  expect(paper).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button",{name:"Refresh inventory"}));
  await waitFor(()=>expect(gear).toHaveBeenCalledTimes(4));
  let old!:(value:unknown)=>void;
  directions.mockImplementationOnce(()=>new Promise(resolve=>{old=resolve;}));
  fireEvent(document,new Event("visibilitychange"));
  await waitFor(()=>expect(directions).toHaveBeenCalledTimes(4));
  fireEvent(document,new Event("visibilitychange"));
  await screen.findByRole("button",{name:"Action spent"});
  const {act}=await import("@testing-library/react");
  await act(async()=>old({status:"directions",grants:[],economy:{
    balances:[{label:"Action",key:"action",left:1}],active:true,rulings:[],locked:[]}}));
  expect(screen.queryByRole("button",{name:"Action ready"})).toBeNull();
  expect(screen.getByRole("button",{name:"Action spent"})).toBeVisible();
  expect(spell).toHaveAttribute("aria-expanded","true");
  for(const kind of ["summon-panel","attack-wizard tracker-cast"]){
    const form=document.createElement("section");
    form.className=kind;
    document.body.append(form);
    const prior=gear.mock.calls.length;
    await act(async()=>{fireEvent(document,new Event("visibilitychange"));});
    expect(gear).toHaveBeenCalledTimes(prior);
    form.remove();
    await waitFor(()=>expect(gear).toHaveBeenCalledTimes(prior+1));
  }
});

it("forgets a prepared sheet on access change and rejects late results",async()=>{
  const {setNativeGraphAccessToken}=await import("../api/liveTransport");
  const {act}=await import("@testing-library/react");
  const value=draft();
  Object.assign(value.entities[0],{mechanics_snapshot:null,player_sheet:{
    native_world_id:"n",pc_id:"p",revision:2,operation_id:"op",initiative_bonus:null}});
  let deliver!:(result:players.Catalog)=>void;
  const request=vi.spyOn(players,"roster").mockImplementationOnce(()=>new Promise(resolve=>{deliver=resolve;}))
    .mockRejectedValue(Error("no access"));
  const ui=render(<CombatRosterWorkspace playerWorld="w" draft={value} renderRow={row}/>);
  try{
    fireEvent.click(screen.getByText("Project Bridge brute"));
    await waitFor(()=>expect(request).toHaveBeenCalledOnce());
    act(()=>setNativeGraphAccessToken("different-scope"));
    await screen.findByText(/Pinned sheet unavailable/);
    await act(async()=>deliver({native_world_id:"n",sheets:[{pc_id:"p",revision:2,operation_id:"op",
      sheet:{...fromFields([]),name:"Earlier identity"}}]} as players.Catalog));
    expect(screen.queryByText("Earlier identity")).toBeNull();
  }finally{ui.unmount();setNativeGraphAccessToken(null);}
});

it("preloads the saved renderer only for active snapshots and measures an opted-in switch",async()=>{
  const {CombatSavedStatblock}=await import("./CombatMechanicsInspection");
  const preload=vi.spyOn(CombatSavedStatblock,"preload");
  const value=draft();
  const {rerender}=render(board({...value,entities:[{...value.entities[0],defeated:true}]}));
  expect(preload).not.toHaveBeenCalled();
  expect(document.querySelector(".combat-sheet-timing")).toBeNull();
  const url=location.href;
  history.replaceState(null,"","#sheet-timing");
  try{
    rerender(board(value));
    expect(preload).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText("Project Bridge brute"));
    await screen.findByText("Ironhide Brute");
    expect(await screen.findByText(/ms · 0 later changes/)).toBeTruthy();
  }finally{history.replaceState(null,"",url);}
});

it("allows an explicit citation lookup after a failed background index check",async()=>{
  vi.resetModules();
  const {reference,preloadSpellReference}=await import("../spells/reference");
  const digest=vi.spyOn(crypto.subtle,"digest").mockRejectedValueOnce(Error("unavailable"));
  expect(await preloadSpellReference()).toBeUndefined();
  expect((await reference({name:"Hex"})).excerpt).toBeTruthy();
  expect(digest.mock.calls.length).toBeGreaterThan(1);
});

it("ends a local timing sample cleanly on cancellation or missing source",async()=>{
  const {timeSheet}=await import("./sheetTiming");
  const panel=document.createElement("aside"),result=document.createElement("output");
  const stop=timeSheet(panel,performance.now(),result);
  stop();
  expect(result.textContent).toContain("interrupted");
  const release=timeSheet(panel,performance.now(),result);
  panel.innerHTML='<p role="alert">No sheet</p>';
  await waitFor(()=>expect(result.textContent).toBe("Sheet unavailable"));
  release();
});

it("warms unplaced saved readings and balances without asking for World items",async()=>{
  const value=draft();
  Object.assign(value.entities[0],{hp:15,mechanics_snapshot:null,player_sheet:{native_world_id:"n",pc_id:"p",revision:2,operation_id:"op",initiative_bonus:null}});
  const record={pc_id:"p",revision:2,operation_id:"op",digest:"digest",
    sheet:{...fromFields([]),name:"Scout",level:2,inventory:"Old rope",spellcasting:"Light"},created_at:"2026-01-01"};
  vi.spyOn(players,"roster").mockResolvedValue({native_world_id:"n",binding_version:4,sheets:[record]} as players.Catalog);
  const reading=vi.spyOn(players,"readCharacter").mockResolvedValue(null);
  const gear=vi.spyOn(combatApi,"readEncounterInventory").mockRejectedValue(Error("not placed"));
  const allowances=vi.fn().mockResolvedValue({balances:[{label:"Action",key:"action",left:1}],active:true,rulings:[],locked:[]});
  const page=(revision:number,pending=false)=><EncounterInventory.Provider value={{saved:{
    world_id:"w",encounter_id:"e",revision,draft:value
  } as CombatEncounterRecord}}>
    <CombatRosterWorkspace draft={value} playerWorld="w" turnPending={pending} renderRow={row}
      casting={{key:String(revision),allowances} as unknown as Casting}/>
  </EncounterInventory.Provider>;
  const {rerender}=render(page(1));
  await waitFor(()=>expect(reading).toHaveBeenCalledOnce());
  for(let i=0;i<2;i++){
    fireEvent.click(screen.getByText("Project Bridge brute"));
    expect(screen.getByRole("button",{name:"Action ready"})).toBeVisible();
    expect(screen.getByText(/Place this encounter/)).toBeInTheDocument();
    expect(screen.queryByText(/Loading spells|Checking turn/)).toBeNull();
    fireEvent.click(screen.getByRole("button",{name:"Close projected statblock"}));
  }
  expect(allowances).toHaveBeenCalledOnce();
  expect(reading).toHaveBeenCalledOnce();
  rerender(page(1,true));
  fireEvent.click(screen.getByText("Project Bridge brute"));
  expect(screen.queryByRole("button",{name:"Action ready"})).toBeNull();
  allowances.mockResolvedValue({balances:[{label:"Action",key:"action",left:0}],active:true,rulings:[],locked:[]});
  rerender(page(2));
  expect(screen.queryByRole("button",{name:"Action ready"})).toBeNull();
  expect(await screen.findByRole("button",{name:"Action spent"})).toBeVisible();
  expect(allowances).toHaveBeenCalledTimes(2);
  expect(reading).toHaveBeenCalledTimes(2);
  expect(gear).not.toHaveBeenCalled();
});
