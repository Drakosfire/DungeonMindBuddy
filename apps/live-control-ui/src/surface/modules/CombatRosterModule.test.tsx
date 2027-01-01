import {LineupProvider,useSavedLineup} from "../../agentInteraction/savedLineup";
import {CombatRecoverySession} from "../../combat/combatRecovery";
import {combatNoteKey,observeDocumentReceipt} from "../../agentInteraction/documentReceipt";
import * as playersApi from '../../players/api';
import {fromFields} from '../../players/importSheet';
import {playerActor} from '../../players/CombatPlayers';
import {rollEnemyInitiative} from '../../combat/combatTurn';
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {testCombatLocks} from "../../combat/combatRecovery.testSupport";
import {combatRecoveryKey, combatSelectionKey} from "../../combat/combatRecovery";
import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";

import * as liveApi from "../../api/liveApi";
import type { CombatMechanicsSnapshot } from "../../combat/combatTypes";
import type { WorldMechanicsAssociation } from "../../api/worldMechanicsTypes";
import * as combatApi from "../../combat/combatApi";
import type { CombatEncounterRecord } from "../../combat/combatTypes";
import * as selectedWorld from "../../selectedWorld/SelectedWorldContext";
import {duplicateCombatant} from '../../combat/CombatDuplicate';
import { CombatRosterModule } from "./CombatRosterModule";
import {manualCombatRecord} from '../../combat/ManualCombat.testSupport';
import {TourRunProvider} from "../../guidedTour/RunScope";
import type {TourOwnerReading} from "../../guidedTour/GuidedTour";
import type {WorldPlayRunRecordV2} from "../../api/types";
const tourReadings=vi.hoisted(()=>new Map<string,TourOwnerReading>());
vi.mock("../../guidedTour/GuidedTour",()=>({useGuidedTour:()=>({tracking:true,captureScope:()=>null}),useTourOwnerReading:(reading:TourOwnerReading|null)=>{if(reading)tourReadings.set(reading.step,reading);}}));

const entity = {
  id: "drake-1",
  name: "Geomantic Drake",
  team: "enemy" as const,
  order: 1,
  init: 14,
  ac: 15,
  hp: 76,
  max_hp: 76,
  temp_hp: 0,
  defeated: false,
  notes: "Guards the pass",
  conditions: [],
  tags: [],
  statblock_path: null,
  statblock_artifact_id: null,
  statblock_title: null,
  corpus_fingerprint: null,
  source: "manual" as const,
  provenance: [], world_identity:null, mechanics_snapshot:null,
};

function record(overrides: Partial<CombatEncounterRecord> = {}): CombatEncounterRecord {
  return {
    encounter_id: "3f620410-21cb-4d18-88d4-5ea5e60b0b14",
    world_id: "elderwyld",
    campaign_id: "longmont-c2",
    session: 29,
    revision: 1,
    ruleset: {
      schema: "dmb_combat_ruleset_v1",
      config_id: "generic.manual-tracking",
      system_id: "generic",
      edition_id: "manual",
      revision: "1",
      mode: "manual_tracking",
      fields: [],
      manual_defaults: {},
    },
    ruleset_digest: "a".repeat(64),
    draft: {
      schema: "dmb_combat_encounter_draft_v1",
      title: "Mireward Gate",
      round: 1,
      active_turn_entity_id: "drake-1",
      round_start_entity_id: "drake-1",
      queue_model: "circular_barrel_v1",
      entities: [entity],
      groups: [],
      provenance: [],
    },
    created_at: "2026-10-17T12:00:00Z",
    updated_at: "2026-10-17T12:00:00Z",
    ...overrides,
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

describe("CombatRosterModule", () => {
  beforeEach(() => {vi.spyOn(combatApi,'listAcceptedCombatMechanics').mockResolvedValue({choices:[],nextOffset:null});tourReadings.clear();localStorage.clear();Object.defineProperty(navigator,'locks',{configurable:true,value:testCombatLocks()});});
  afterEach(() => vi.restoreAllMocks());

  it.each([false,true])('checks a receipt while recovery is opening (manual=%s)',async manual=>{
    const initial=manual?{...manualCombatRecord(),world_id:'elderwyld'}:record();
    const next=structuredClone(initial);
    next.revision++;
    next.draft.entities[0].notes='Arrived during recovery';
    const lock=deferred<void>();
    const open=vi.spyOn(CombatRecoverySession.prototype,'open').mockImplementationOnce(async()=>{
      await lock.promise;
      return {committedMatch:false,recovery:null};
    });
    localStorage.setItem(combatSelectionKey(initial.world_id),initial.encounter_id);
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    const get=vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValueOnce(initial).mockResolvedValue(next);
    mount(undefined,true);
    await waitFor(()=>expect(open).toHaveBeenCalled());
    observeDocumentReceipt({world:initial.world_id,documentId:combatNoteKey(initial.encounter_id),turn:'edit',undone:false});
    lock.resolve();
    expect(await screen.findByDisplayValue('Arrived during recovery')).toBeVisible();
    expect(get).toHaveBeenCalledTimes(2);
  });

  it.each([false,true])("rechecks a delayed Adventure template after subscribing (manual=%s)",async manual=>{
    vi.spyOn(selectedWorld,"useSelectedWorld").mockReturnValue({kind:"managed",worldId:"elderwyld",name:"Elderwyld",documentId:null});
    const initial=manual?{...manualCombatRecord(),world_id:"elderwyld"}:record();
    const next=structuredClone(initial);
    next.revision++;
    next.draft.entities[0].notes="Edited while opening";
    const get=vi.spyOn(combatApi,"getAnyWorldCombatEncounter").mockResolvedValue(next);
    observeDocumentReceipt({world:initial.world_id,documentId:combatNoteKey(initial.encounter_id),turn:"earlier",undone:true});
    render(<CombatRosterModule scope={{worldId:initial.world_id,encounterId:initial.encounter_id,label:"Prepared",initialRecord:initial}}/>);
    expect(await screen.findByDisplayValue("Edited while opening")).toBeVisible();
    expect(get).toHaveBeenCalledTimes(1);
  });

  function mockActorDialogs() {
    const prototype = HTMLDialogElement.prototype;
    const showModal = Object.getOwnPropertyDescriptor(prototype, "showModal");
    const close = Object.getOwnPropertyDescriptor(prototype, "close");
    Object.defineProperties(prototype, {
      showModal: {configurable: true, value(this: HTMLDialogElement) { this.open = true; }},
      close: {configurable: true, value(this: HTMLDialogElement) { this.open = false; }},
    });
    return () => {
      if (showModal) Object.defineProperty(prototype, "showModal", showModal);
      else Reflect.deleteProperty(prototype, "showModal");
      if (close) Object.defineProperty(prototype, "close", close);
      else Reflect.deleteProperty(prototype, "close");
    };
  }

  let restoreActorDialogs: () => void;
  beforeEach(() => { restoreActorDialogs = mockActorDialogs(); });
  afterEach(() => restoreActorDialogs());

  function mount(toolbar?: HTMLDivElement, resumeLast = false) {
    let worldId = "elderwyld";
    vi.spyOn(selectedWorld, "useSelectedWorld").mockImplementation(() => ({
      kind: "managed",
      worldId,
      name: worldId === "elderwyld" ? "Elderwyld" : "Conks and Cons",
      documentId: null,
    }));
    const view = render(<CombatRosterModule resumeLast={resumeLast} toolbar={toolbar} />);
    return {
      ...view,
      setWorld(nextWorldId: string) {
        worldId = nextWorldId;
        view.rerender(<CombatRosterModule resumeLast={resumeLast} toolbar={toolbar} />);
      },
    };
  }

  it.each(['cantrip','paid attack','paid attack from collapsed row','independent slot','ranked slot'])('handles undo of a nonlethal %s from the turn rail without an empty prompt',async(kind)=>{
    const paid=kind!=='cantrip';
    const inspect=kind==='paid attack';
    const pool=kind==='independent slot'?'pact':kind==='ranked slot'?'rank:pilot:reserve':'slot:2';
    const spell=paid?'Scorching Ray':'Fire Bolt';
    const sheet={pc_id:'p',operation_id:crypto.randomUUID(),revision:1,digest:'a'.repeat(64),
      created_at:'',sheet:fromFields([{CharacterName:'Pilot','CLASS  LEVEL':'Pilot 6'}])};
    const initial=record();
    const pc=playerActor(sheet,'w');
    initial.draft.entities.push({...pc,order:2});
    initial.draft.active_turn_entity_id=pc.id;
    localStorage.setItem(combatSelectionKey(initial.world_id),initial.encounter_id);
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);

    vi.spyOn(playersApi,'roster').mockResolvedValue({native_world_id:'w',sheets:[sheet]} as playersApi.Catalog);
    vi.spyOn(playersApi,'companion').mockResolvedValue(null);
    vi.spyOn(playersApi,'stagedOffer').mockResolvedValue(null);
    vi.spyOn(playersApi,'readCharacter').mockResolvedValue({reading:{interpretation:{version:'v',review:'accepted'},
      evidence:{spans:(paid?[spell,'SRD 5.2.1 159','Wizard','Wizard','INT']:[spell,'PHB-2024 274','Eldritch Invocations','Warlock','CHA']).map((text,i)=>({page:1,id:String(i),text,locator:{field:['spellName1','spellPage1','spellSource1','spellCastingClass0','spellCastingAbility0'][i]}}))}}} as playersApi.SavedReading);
    vi.spyOn(combatApi,"castOffers").mockResolvedValue([{occurrence:"0",name:spell,paid}]);
    const cast=vi.spyOn(combatApi,'castDecision').mockImplementation(async(_w,_e,revision,x:any):Promise<any>=>{
      if(paid&&x.undo)throw Error('Slots changed after this cast.');
      if(paid&&!x.slot)return {status:'ask',decision:{kind:'slot',options:[2]},pools:[{level:2,sequence:7,remaining:1,capacity:3}]};
      if(paid){
        expect(x).toMatchObject({slot:2,sequences:{2:7},commit:true});
        if(x.answers.length>1&&x.answers.length<4)return {status:'ask',request:'attack'+x.answers.length,decision:{kind:'attack',target:entity.id,count:1,index:x.answers.length-1,dc:15,bonus:7,dice:{}}};
      }
      if(x.undo)return {status:'saved',record:{...initial,revision:revision+1}};
      if(x.answers.length===(paid?4:2))return {status:'saved',record:{...initial,revision:2,draft:{...initial.draft,
        entities:[{...entity,hp:66},pc],last_cast:{revision:2,hits:1,damage:10,cast:x.cast,undone:false,payment:paid?{pool,remaining:0}:undefined}}}};
      return {status:'ask',request:'q',decision:!x.targets.length?{kind:'targets',count:paid?3:1,eligible:[entity.id]}:
        !x.answers.length?{kind:'attack',target:entity.id,count:1,index:0,dc:15,bonus:7,dice:{}}:
        {kind:'damage',count:2,sides:paid?6:10,target:entity.id,optional:null}};
    });
    mount(undefined,true);
    fireEvent.click(await screen.findByLabelText('Open player sheet for Pilot'));
    const launch=await screen.findByRole('button',{name:'Cast '+spell});
    expect(cast).not.toHaveBeenCalled();
    if(inspect)fireEvent.click(screen.getByRole('button',{name:spell}));
    fireEvent.click(launch);
    for(let i=0;i<(paid?3:1);i++)fireEvent.click(await screen.findByLabelText('Target '+entity.name));
    fireEvent.click(screen.getByText(/Roll attacks/));
    for(const [step,n] of (paid?[20,6,20,20]:[20,10]).entries()){
      if(step>=2)await screen.findByText(new RegExp('Attack '+step+' '));
      for(const el of await screen.findAllByLabelText('d'+n))fireEvent.change(el,{target:{value:n===20?'12':'5'}});
      fireEvent.click(screen.getByText('Resolve →'));
    }
    const undo=await screen.findByRole('button',{name:/Undo cast/});
    expect(screen.queryByRole('dialog')).toBeNull();
    if(paid){
      expect(cast.mock.calls[0][3]).toMatchObject({commit:!inspect});
      expect(undo.textContent).toMatch(pool==='slot:2'?/Spent 1 level 2 slot$/:/Spent 1 slot$/);
      fireEvent.click(undo);
      await screen.findByText(/Slots changed after this cast/);
      expect(screen.getByRole('button',{name:/Undo cast/})).toBeTruthy();
      return;
    }
    fireEvent.click(undo);
    await waitFor(()=>expect(screen.queryByText(/Undo cast/)).toBeNull());
    expect(cast).toHaveBeenCalledTimes(5);
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('commits the live resource and prompts together before resolving the initial save',async()=>{
    const sheet={pc_id:'p',operation_id:crypto.randomUUID(),revision:1,digest:'a'.repeat(64),
      created_at:'',sheet:fromFields([{CharacterName:'Pilot','CLASS  LEVEL':'Pilot 6'}])};
    const initial=record();
    const pc=playerActor(sheet,'w');
    initial.draft.entities.push({...pc,order:2});
    initial.draft.active_turn_entity_id=pc.id;
    localStorage.setItem(combatSelectionKey(initial.world_id),initial.encounter_id);
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'turnAllowances').mockResolvedValue({active:true,replay:false,hold:null,paid:null,magic:null,
      attacks:1,locked:[],rulings:[],balances:[{key:"action",left:1,label:"Action"}]});
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_id,revision,draft)=>({...initial,revision:revision+1,
      draft:{...draft,expenditures:["action","slot"].map(pool=>({event:"draft-"+revision,actor:pc.id,units:1,voided:false,pool}))}}));
    vi.spyOn(playersApi,'roster').mockResolvedValue({native_world_id:'w',sheets:[sheet]} as playersApi.Catalog);
    vi.spyOn(playersApi,'companion').mockResolvedValue(null);
    vi.spyOn(playersApi,'readCharacter').mockResolvedValue({reading:{interpretation:{version:'v',review:'accepted'},
      evidence:{spans:[{page:1,id:'s',text:'Sleep',locator:{field:'spellName1'}}]}}} as playersApi.SavedReading);
    vi.spyOn(playersApi,'stagedOffer').mockResolvedValue({name:'Sleep',occurrence:'s',version:'v',sequence:1,remaining:2,
      pool:{id:'pact',level:3,capacity:2,label:'Pact',refresh:'Rest'},dc:15,save:'Wisdom',rounds:10,initial:'Incapacitated',
      final:'Unconscious',description:'Choose targets.',guidance:'Check immunity',ends_on_damage:true,concentration:true,repeat:'target.end'});
    mount(undefined,true);
    fireEvent.click(await screen.findByLabelText('Open player sheet for Pilot'));
    fireEvent.click(await screen.findByRole('button',{name:'Cast Sleep'}));
    fireEvent.click(await screen.findByRole('checkbox',{name:entity.name}));
    fireEvent.click(screen.getByRole('button',{name:/Cast · Level 3/}));
    const dialog=await screen.findByRole('dialog',{name:'Ongoing effects'});
    expect(save).toHaveBeenCalledTimes(1);
    expect(save.mock.calls[0][3].pools?.[0].remaining).toBe(1);
    expect(save.mock.calls[0][3].effects?.pending[0].actor_id).toBe(entity.id);
    fireEvent.click(within(dialog).getByText('Failure'));
    expect(await screen.findByText(/◇ Incapacitated/)).toBeVisible();
  });

  it('resumes the remembered encounter only in its World and skips stale selections', async () => {
    const saved = record();
    localStorage.setItem(combatSelectionKey(saved.world_id), saved.encounter_id);
    localStorage.setItem(combatSelectionKey('another'), 'missing');
    vi.spyOn(combatApi, 'listWorldCombatEncounterPicker').mockResolvedValue([saved]);
    const read = vi.spyOn(combatApi, 'getAnyWorldCombatEncounter').mockResolvedValue(saved);
    const view = mount(undefined, true);
    expect(await screen.findByLabelText('Encounter title')).toHaveValue(saved.draft.title);
    view.setWorld('another');
    await screen.findByLabelText('New encounter title');
    expect(screen.queryByLabelText('Encounter title')).toBeNull();
    expect(read).toHaveBeenCalledTimes(1);
  });

  it('opens directly, keeps the loaded selection on failure and protects pending edits', async () => {
    const first = record();
    const second = {...first, encounter_id:'second', draft:{...first.draft, title:'Second'}};
    localStorage.setItem(combatSelectionKey(first.world_id), first.encounter_id);
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([first, second]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValueOnce(first)
      .mockRejectedValueOnce(new Error('Unavailable')).mockResolvedValueOnce(second).mockResolvedValue(first);
    mount(undefined,true);
    await screen.findByLabelText('Encounter title');
    const select = screen.getByLabelText('Encounter');
    await userEvent.selectOptions(select,second.encounter_id);
    expect(await screen.findByRole('alert')).toHaveTextContent('Unavailable');
    expect(select).toHaveValue(first.encounter_id);
    await userEvent.selectOptions(select,second.encounter_id);
    await waitFor(()=>expect(select).toHaveValue(second.encounter_id));
    expect(screen.getByLabelText('Encounter title')).toHaveValue('Second');
    await userEvent.selectOptions(select,first.encounter_id);
    await waitFor(()=>expect(select).toHaveValue(first.encounter_id));
    fireEvent.change(screen.getByLabelText('Encounter title'), {target:{value:''}});
    expect(select).toBeDisabled();
  });

  it('keeps other encounters accessible when a remembered manual encounter is locked', async () => {
    const manual = {...manualCombatRecord(), world_id: 'elderwyld', encounter_id: 'locked'};
    const other = record();
    localStorage.setItem(combatSelectionKey('elderwyld'), manual.encounter_id);
    vi.spyOn(combatApi, 'listWorldCombatEncounterPicker').mockResolvedValue([manual, other]);
    vi.spyOn(combatApi, 'getAnyWorldCombatEncounter').mockResolvedValueOnce(manual).mockResolvedValue(other);
    let release!: () => void;
    const held = new Promise<void>(resolve => { release = resolve; });
    const lock = navigator.locks.request(combatRecoveryKey('elderwyld', manual.encounter_id), {ifAvailable:true}, () => held);
    try {
      mount(undefined, true);
      expect(await screen.findByRole('alert')).toHaveTextContent('another view');
      await userEvent.selectOptions(screen.getByLabelText('Encounter'), other.encounter_id);
      expect(screen.queryByRole('button', {name:'Open'})).toBeNull();
      expect(await screen.findByLabelText('Encounter title')).toHaveValue(other.draft.title);
    } finally { release(); await lock; }
  });

  it.each([false, true])("uses the standalone header without duplicating editor controls (custom=%s)", async custom => {
    const initial = custom ? {...manualCombatRecord(), world_id: "elderwyld"} : record();
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter").mockResolvedValue(initial);
    const toolbar = document.createElement("div");
    document.body.append(toolbar);
    const header = within(toolbar);
    const view = mount(toolbar);
    try {
      await header.findByRole("option", {name: /rev 1/});
      expect(header.queryByRole("button", {name: "Save"})).toBeNull();
      await userEvent.selectOptions(header.getByRole("combobox", {name:"Encounter"}), initial.encounter_id);
      await userEvent.click(header.getByRole("button", {name:"Open"}));
      const save = await header.findByRole("button", {name:"Save", exact:true});
      expect(within(view.container).queryByRole("button", {name:"Save", exact:true})).toBeNull();
      expect(save).toBeDisabled();
      if (custom) {
        await userEvent.click(await screen.findByRole("button", {name:"Start turns"}));
      } else {
        await userEvent.click(header.getByRole("button", {name:"Next turn"}));
        expect(header.queryByRole("button", {name:/Add combatant/})).toBeNull();
        expect(screen.getByRole("button", {name:"＋ Add combatant"})).toBeVisible();
        const setup = header.getByLabelText("Encounter options");
        await userEvent.click(setup);
        expect(header.getByRole("button", {name:"Sort initiative"})).toBeVisible();
        const title = header.getByLabelText("Encounter title");
        fireEvent.keyDown(title, {key:"Escape"});
        expect(setup).toHaveFocus();
        expect(setup.closest("details")).not.toHaveAttribute("open");
      }
      await waitFor(() => expect(save).toBeEnabled());
      if (custom) {
        const manual = manualCombatRecord();
        vi.spyOn(combatApi, "saveManualCombatEncounter").mockImplementation(async (world_id, encounter_id, revision, draft) =>
          ({...manual, world_id, encounter_id, revision: revision + 1, draft}));
        await userEvent.click(save);
        await header.findByText("Saved");
        fireEvent.change(screen.getByLabelText("Encounter title"), {target:{value:"Revised"}});
        await header.findByText("Unsaved");
        expect(screen.queryByText("Encounter saved.")).toBeNull();
        const pending = deferred<void>();
        vi.mocked(combatApi.saveManualCombatEncounter).mockImplementationOnce(async (world_id, encounter_id, revision, draft) => {
          await pending.promise;
          return {...manual, world_id, encounter_id, revision: revision + 1, draft};
        });
        expect(await header.findByText("Saving…", {}, {timeout:2500})).toHaveClass('sr-only');
        expect(save).toHaveTextContent('Save');
        pending.resolve();
        await header.findByText("Saved");
        expect(screen.queryByText("Encounter saved.")).toBeNull();
      }
    } finally { view.unmount(); toolbar.remove(); }
  });

  it("publishes only a settled saved lineup and follows autosave", async()=>{
    const initial=record();
    const pending=deferred<CombatEncounterRecord>();
    vi.spyOn(selectedWorld,"useSelectedWorld").mockReturnValue({
      kind:"managed",worldId:"elderwyld",name:"Elderwyld",documentId:null,
    });
    vi.spyOn(combatApi,"listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi,"getAnyWorldCombatEncounter").mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,"saveWorldCombatEncounter").mockReturnValueOnce(pending.promise);
    function Probe(){
      const pin=useSavedLineup("elderwyld",{surface:"workspace",instance:"admission-combat"});
      return <span data-testid="lineup">{pin ? pin.encounter_id+"@"+pin.revision : "none"}</span>;
    }
    const toolbar=document.createElement("div");
    document.body.append(toolbar);
    const view=render(<LineupProvider><Probe/><CombatRosterModule toolbar={toolbar}/></LineupProvider>);
    try {
      await screen.findByRole("option",{name:"Mireward Gate · rev 1"});
      await userEvent.selectOptions(screen.getByLabelText("Encounter"),initial.encounter_id);
      await userEvent.click(screen.getByRole("button",{name:"Open"}));
      const notes=await screen.findByLabelText("Notes for Geomantic Drake");
      const pin=screen.getByTestId("lineup");
      expect(pin).toHaveTextContent(initial.encounter_id+"@1");
      fireEvent.change(notes,{target:{value:"Behind cover"}});
      expect(pin).toHaveTextContent("none");
      await waitFor(()=>expect(save).toHaveBeenCalledTimes(1),{timeout:2500});
      expect(pin).toHaveTextContent("none");
      pending.resolve({...initial,revision:2,draft:save.mock.calls[0][3]});
      await waitFor(()=>expect(pin).toHaveTextContent(initial.encounter_id+"@2"));
    } finally { view.unmount(); toolbar.remove(); }
  });

  it('keeps the roster stationary and editable across a background save', async () => {
    const toolbar = document.createElement('div');
    document.body.append(toolbar);
    const initial = record();
    const pending = deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    const read = vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save = vi.spyOn(combatApi,'saveWorldCombatEncounter').mockReturnValueOnce(pending.promise);
    const view = mount(toolbar);
    try {
      await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
      await userEvent.selectOptions(screen.getByLabelText('Encounter'),initial.encounter_id);
      await userEvent.click(screen.getByRole('button',{name:'Open'}));
      const notes = await screen.findByLabelText('Notes for Geomantic Drake') as HTMLTextAreaElement;
      notes.focus();
      fireEvent.change(notes,{target:{value:'Behind cover'}});
      notes.setSelectionRange(3,3);
      await waitFor(()=>expect(save).toHaveBeenCalledTimes(1),{timeout:2500});
      expect(screen.queryByText('Saving exact request…')).toBeNull();
      expect(within(toolbar).getByRole('button',{name:'Next turn'})).toBeEnabled();
      expect(within(toolbar).getByRole('status')).toHaveClass('sr-only');
      expect(notes).toHaveFocus();
      pending.resolve({...initial,revision:2,draft:save.mock.calls[0][3]});
      await screen.findByRole('option',{name:'Mireward Gate · rev 2'});
      expect(notes).toHaveFocus();
      expect(notes.selectionStart).toBe(3);
      expect(read).toHaveBeenCalledTimes(1);
    } finally { view.unmount(); toolbar.remove(); }
  });

  it('makes an independent custom copy of a pinned player without reusing the sheet or turn state',()=>{
    const player={...entity,team:'pc' as const,waiting_to_enter:true,defeated:true,name:'M'.repeat(160),
      player_sheet:{native_world_id:'native',pc_id:'pc1',revision:3,operation_id:'op',initiative_bonus:2}};
    const copy=duplicateCombatant(player,[player]);
    expect(copy.player_sheet).toBeUndefined();
    expect(copy.waiting_to_enter).toBeUndefined();
    expect(copy.name).toHaveLength(160);
    expect(copy).toMatchObject({team:'pc',source:'manual',defeated:false,ac:15,hp:76});
    expect(player.player_sheet.pc_id).toBe('pc1');
  });

  it.each(['sheet','World'])('does not append a stale %s link until the user explicitly chooses a custom copy',async(kind)=>{
    const snapshot={origin:'world_accepted_mechanics_v1',managed_world_id:'elderwyld',draft_id:'old',draft_version:2} as CombatMechanicsSnapshot;
    const world_identity={managed_world_id:'elderwyld',native_world_id:'native',binding_version:1,graph_revision_id:'rev',node_id:'a',label:'Original',kind:'npc',role:'',campaign_scope:null};
    vi.spyOn(liveApi,'listWorldCreatures').mockResolvedValue({schema:'dmb_native_world_creatures_v1',managed_world_id:'elderwyld',native_world_id:'other',binding_version:2,revision_id:'rev2',completeness:'complete',targets:[]});
    const initial=record({draft:{...record().draft,entities:[{...entity,...(kind==='sheet'?{mechanics_snapshot:snapshot}:{world_identity})}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'previewAcceptedCombatMechanics').mockRejectedValue(Error('revision changed'));
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByLabelText('Encounter'),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    fireEvent.contextMenu(await screen.findByLabelText('Name for Geomantic Drake'));
    await userEvent.click(screen.getByRole('menuitem',{name:'Duplicate'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not verify');
    expect(screen.queryByLabelText('Name for Geomantic Drake 2')).toBeNull();
    expect(save).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('menuitem',{name:'Duplicate as custom'}));
    await screen.findByText('Saved · rev 2',{},{timeout:2500});
    expect(save.mock.calls[0][3].entities[1].mechanics_snapshot).toBeNull();
  });

  it('duplicates fresh rows without changing the active actor or original and supports keyboard dismissal',async()=>{
    const initial=record({draft:{...record().draft,entities:[{...entity,hp:2,temp_hp:3,conditions:['Prone']}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByLabelText('Encounter'),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const input=await screen.findByLabelText('Name for Geomantic Drake');
    fireEvent.keyDown(input,{key:'F10',shiftKey:true});
    await userEvent.keyboard('{Escape}');
    expect(input).toHaveFocus();
    expect(screen.queryByRole('menu')).toBeNull();
    for(const suffix of [2,3]){
      fireEvent.contextMenu(input);
      await userEvent.click(screen.getByRole('menuitem',{name:'Duplicate'}));
      expect(screen.getByLabelText('Name for Geomantic Drake '+suffix)).toBeInTheDocument();
    }
    await screen.findByText('Saved · rev 2',{},{timeout:2500});
    const submitted=save.mock.calls[0][3];
    expect(submitted.active_turn_entity_id).toBe(entity.id);
    expect(submitted.entities[0]).toEqual(initial.draft.entities[0]);
    expect(submitted.entities[1]).toMatchObject({hp:76,max_hp:76,ac:15,temp_hp:0,conditions:[],notes:'',init:null});
    expect(new Set(submitted.entities.map(e=>e.id)).size).toBe(3);
  });

  it('autosaves inline edits and conditions from the effects panel on the same actor', async () => {
    const initial = record();
    vi.spyOn(combatApi, 'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi, 'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save = vi.spyOn(combatApi, 'saveWorldCombatEncounter').mockImplementation(async (_world, _id, revision, draft) =>
      record({revision: revision + 1, draft}));
    mount();
    await screen.findByRole('option', {name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByLabelText('Encounter'), initial.encounter_id);
    await userEvent.click(screen.getByRole('button', {name:'Open'}));
    const row = within(await screen.findByRole('row', {name:/Geomantic Drake/}));
    const name = row.getByLabelText('Name for Geomantic Drake');
    vi.spyOn(Storage.prototype, 'setItem').mockImplementationOnce(() => { throw new Error('Storage quota exceeded'); });
    fireEvent.change(name, {target:{value:'Rejected name'}});
    expect(name).toHaveValue('Geomantic Drake');
    expect(screen.getByRole('alert')).toHaveTextContent('Storage quota exceeded');
    for (const [field, value] of Object.entries({
      Initiative:'-2', Team:'ally', AC:'17', HP:'21', 'Maximum HP':'45', 'Temp HP':'5',
      Notes:'Behind cover', Name:'River Drake',
    })) {
      const input = row.getByLabelText(field + ' for Geomantic Drake');
      expect(input).toBeVisible();
      fireEvent.change(input, {target:{value}});
    }
    expect(screen.queryByRole('dialog')).toBeNull();
    const button=row.getByLabelText('Effects for River Drake');
    for(const value of ['Prone','Stunned']){
      fireEvent.click(button);
      fireEvent.change(screen.getByLabelText('Condition name'),{target:{value}});
      fireEvent.click(within(screen.getByRole('dialog')).getByText('Add'));
    }
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(button).toHaveAttribute('aria-description','Prone, Stunned');
    await screen.findByText('Saved · rev 2', {}, {timeout:2500});
    expect(save.mock.calls[0][3].entities[0]).toMatchObject({
      id:entity.id, name:'River Drake', init:-2, team:'ally', ac:17, hp:21, max_hp:45, temp_hp:5,
      conditions:['Prone','Stunned'], notes:'Behind cover',
    });
    fireEvent.click(row.getByLabelText('Remove Prone from River Drake'));
    expect(row.queryByText('Prone')).toBeNull();
    expect(row.getByText('Stunned')).toBeVisible();
    expect(screen.queryByRole('dialog')).toBeNull();
    await screen.findByText('Saved · rev 3', {}, {timeout:2500});
    expect(save.mock.calls[1][3].entities[0].conditions).toEqual(['Stunned']);
  });

  it("renders known zero separately from unrecorded HP and uses the existing draft for quick adjustments", async () => {
    const initial = record({draft: {...record().draft, entities: [
      {...entity, hp: 0, max_hp: 76},
      {...entity, id: "unknown", name: "Uncharted Guardian", order: 2, hp: null},
    ]}});
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter").mockResolvedValue(initial);
    const save = vi.spyOn(combatApi, "saveWorldCombatEncounter");
    mount();
    await screen.findByRole("option", {name: "Mireward Gate · rev 1"});
    await userEvent.selectOptions(screen.getByRole("combobox", {name: "Encounter"}), initial.encounter_id);
    await userEvent.click(screen.getByRole("button", {name: "Open"}));

    const drake = within(await screen.findByRole("row", {name: /Geomantic Drake/}));
    const unknown = within(screen.getByRole("row", {name: /Uncharted Guardian/}));
    expect(drake.getByLabelText("HP for Geomantic Drake")).toHaveValue("0");
    expect(drake.getByRole("meter")).toHaveAttribute("value", "0");
    expect(unknown.getByLabelText("HP for Uncharted Guardian")).toHaveValue("");
    expect(unknown.queryByRole("meter")).not.toBeInTheDocument();
    await userEvent.click(unknown.getByRole('button',{name:'Turn and HP for Uncharted Guardian'}));
    await userEvent.click(screen.getByRole('button',{name:'Heal',exact:true}));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter numeric HP');
    expect(unknown.getByLabelText('HP for Uncharted Guardian')).toHaveValue('');
    await userEvent.click(screen.getByRole('button',{name:'Done',exact:true}));
    expect(screen.queryByRole("columnheader", {name: "Adjust HP"})).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole('button',{name:'Turn and HP for Geomantic Drake'}));
    await userEvent.click(screen.getByRole('button',{name:'Heal',exact:true}));
    await userEvent.click(screen.getByRole('button',{name:'Done',exact:true}));
    expect(drake.getByLabelText("HP for Geomantic Drake")).toHaveValue("1");
    expect(drake.getByRole("meter")).toHaveAttribute("value", "1");
    expect(save).not.toHaveBeenCalled();
  });

  it('freezes a manual editor throughout a pending replacement Open',async()=>{
    const manual={...manualCombatRecord(),world_id:'elderwyld'},other=record();
    const opening=deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([manual,other]);
    const get=vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValueOnce(manual).mockReturnValueOnce(opening.promise);
    mount();await screen.findByRole('option',{name:'Crossing · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),manual.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(screen.getByLabelText('Position for Crew')).toBeEnabled());
    await waitFor(()=>expect(screen.getByRole('combobox',{name:'Encounter'})).toBeEnabled());
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),other.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open',exact:true}));
    expect(get).toHaveBeenCalledTimes(2);
    expect(screen.getByLabelText('Position for Crew')).toBeDisabled();
    expect(screen.getByLabelText('Participant name')).toBeDisabled();
    opening.resolve(other);await screen.findByLabelText('HP for Geomantic Drake');
  });

  it("requires an explicit open instead of guessing which encounter to load", async () => {
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([record()]);
    const getSpy = vi.spyOn(combatApi, "getAnyWorldCombatEncounter").mockResolvedValue(record());

    mount();

    expect(await screen.findByRole("option", { name: "Mireward Gate · rev 1" })).toBeInTheDocument();
    expect(screen.queryByText("Geomantic Drake")).not.toBeInTheDocument();
    expect(getSpy).not.toHaveBeenCalled();

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), record().encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));

    expect(await screen.findAllByText("Geomantic Drake")).not.toHaveLength(0);
    expect(getSpy).toHaveBeenCalledWith("elderwyld", record().encounter_id);
    expect(screen.getByText(/generic · manual · config rev 1/i)).toBeInTheDocument();
  });

  it('saves defense and maximum overrides without healing, changing source mechanics or touching a sibling',async()=>{
    const resource=(await import('../../../../../tests/fixtures/statblocks/v1/exact-revision-response.json')).default;
    const snapshot={origin:'world_accepted_mechanics_v1',managed_world_id:'elderwyld',draft_id:'22222222-2222-4222-8222-222222222222',draft_version:3,
      acceptance_operation_id:'accept-one',acceptance_request_digest:'sha256:'+'a'.repeat(64),accepted_from_draft_version:1,accepted_from_candidate_id:null,
      locator:{provider:'dungeonmind',statblock_id:resource.statblock_id,revision_id:resource.revision_id,contract:resource.contract,contract_version:resource.contract_version,definition_digest:resource.definition_digest},
      resource,snapshot_digest:'sha256:'+'b'.repeat(64)} as CombatMechanicsSnapshot;
    const sibling={...entity,id:'watch',name:'Watch guard',order:2};
    const initial=record({draft:{...record().draft,entities:[{...entity,mechanics_snapshot:snapshot},sibling]}});
    const sourceBefore=JSON.stringify(snapshot);
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await userEvent.click(await screen.findByRole('button',{name:'Keep statblock open for Geomantic Drake'}));
    const projection=screen.getByRole('complementary',{name:'Projected statblock for Geomantic Drake'});
    expect(await within(projection).findByRole('heading',{name:'Ironhide Brute'})).toBeInTheDocument();
    fireEvent.change(await screen.findByLabelText('AC for Geomantic Drake'),{target:{value:'21'}});
    fireEvent.change(screen.getByLabelText('Maximum HP for Geomantic Drake'),{target:{value:'30'}});
    expect(screen.getByLabelText('HP for Geomantic Drake')).toHaveValue('76');
    await userEvent.click(screen.getByRole('button',{name:'Turn and HP for Geomantic Drake'}));
    await userEvent.click(screen.getByRole('button',{name:'Heal',exact:true}));
    await userEvent.click(screen.getByRole('button',{name:'Done',exact:true}));
    expect(screen.getByLabelText('HP for Geomantic Drake')).toHaveValue('76');
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
    await screen.findByText('Saved · rev 2');
    expect(save.mock.calls[0][3]).toEqual({...initial.draft,entities:[{...initial.draft.entities[0],ac:21,max_hp:30},sibling]});
    expect(JSON.stringify(snapshot)).toBe(sourceBefore);
    expect(projection).toBeInTheDocument();
    expect(within(projection).getByText('68 (8d10+24)')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('AC for Geomantic Drake'),{target:{value:'10'}});
    await userEvent.click(screen.getByText("…", {selector: "summary"}));
    await userEvent.click(screen.getByRole('button',{name:'Revert',exact:true}));
    expect(screen.getByLabelText('AC for Geomantic Drake')).toHaveValue('21');
    expect(screen.getByLabelText('Maximum HP for Geomantic Drake')).toHaveValue('30');
  });

  it('keeps a descriptive fractional maximum out of integer healing arithmetic',async()=>{
    const initial=record({draft:{...record().draft,entities:[{...entity,hp:10}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    fireEvent.change(await screen.findByLabelText('Maximum HP for Geomantic Drake'),{target:{value:'10.5'}});
    await userEvent.click(screen.getByRole('button',{name:'Turn and HP for Geomantic Drake'}));
    await userEvent.click(screen.getByRole('button',{name:'Heal',exact:true}));
    await userEvent.click(screen.getByRole('button',{name:'Done',exact:true}));
    expect(screen.getByLabelText('HP for Geomantic Drake')).toHaveValue('11');
    expect(screen.getByLabelText('Maximum HP for Geomantic Drake')).toHaveValue('10.5');
    expect(screen.queryByRole('alert')).toBeNull();
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
    await screen.findByText('Saved · rev 2');
    expect(save.mock.calls[0][3].entities[0]).toMatchObject({hp:11,max_hp:'10.5'});
  });

  it('preserves descriptive defenses and maxima, and saves blank fields as unset rather than zero',async()=>{
    const initial=record();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    fireEvent.change(await screen.findByLabelText('AC for Geomantic Drake'),{target:{value:'Shielded'}});
    fireEvent.change(screen.getByLabelText('Maximum HP for Geomantic Drake'),{target:{value:'Variable'}});
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
    await screen.findByText('Saved · rev 2');
    expect(save.mock.calls[0][3].entities[0]).toMatchObject({ac:'Shielded',max_hp:'Variable',hp:76});
    await userEvent.clear(screen.getByLabelText('AC for Geomantic Drake'));
    await userEvent.clear(screen.getByLabelText('Maximum HP for Geomantic Drake'));
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
    await screen.findByText('Saved · rev 3');
    expect(save.mock.calls[1][3].entities[0]).toMatchObject({ac:null,max_hp:null,hp:76});
  });

  it("locks encounter edits while opening a replacement draft", async () => {
    const current = record();
    const target = record({
      encounter_id: "76ba03ae-47ee-4b4a-b1b6-caf4822727a7",
      draft: { ...record().draft, title: "Second encounter" },
    });
    const pendingOpen = deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([current, target]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter")
      .mockResolvedValueOnce(current)
      .mockReturnValueOnce(pendingOpen.promise);

    mount();
    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), current.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    const title = await screen.findByLabelText("Encounter title");

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), target.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));

    expect(title).toBeDisabled();
    expect(screen.getByLabelText("Notes for Geomantic Drake")).toBeDisabled();
    expect(screen.getByLabelText('AC for Geomantic Drake')).toBeDisabled();
    expect(screen.getByLabelText('Maximum HP for Geomantic Drake')).toBeDisabled();
    await userEvent.type(title, "Edit during open");
    expect(title).toHaveValue("Mireward Gate");

    pendingOpen.resolve(target);
    await waitFor(() => expect(screen.getByLabelText("Encounter title")).toHaveValue("Second encounter"));
    expect(screen.queryByText("Unsaved changes")).not.toBeInTheDocument();
  });

  it("locks encounter edits while creating a replacement encounter", async () => {
    const current = record();
    const created = record({
      encounter_id: "aa73015d-4cc6-4d4f-845e-110bd84b7711",
      draft: { ...record().draft, title: "New encounter", entities: [] },
    });
    const pendingCreate = deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([current]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter").mockResolvedValue(current);
    vi.spyOn(combatApi, "createWorldCombatEncounter").mockReturnValue(pendingCreate.promise);

    mount();
    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), current.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    const title = await screen.findByLabelText("Encounter title");
    await userEvent.click(screen.getByText("…", {selector: "summary"}));
    await userEvent.clear(screen.getByRole("textbox", { name: "New encounter title" }));
    await userEvent.type(screen.getByRole("textbox", { name: "New encounter title" }), "New encounter");
    await userEvent.click(screen.getByRole("checkbox",{name:"Practice only"}));
    await userEvent.click(screen.getByRole("button", { name: "Create" }));

    expect(title).toBeDisabled();
    expect(screen.getByLabelText("Notes for Geomantic Drake")).toBeDisabled();
    expect(screen.getByRole("textbox", { name: "New encounter title" })).toBeDisabled();
    await userEvent.type(title, "Edit during create");
    expect(title).toHaveValue("Mireward Gate");

    pendingCreate.resolve(created);
    await waitFor(() => expect(screen.getByLabelText("Encounter title")).toHaveValue("New encounter"));
    expect(screen.queryByText("Unsaved changes")).not.toBeInTheDocument();
  });

  it("runs sample turns without an encounter write until explicitly kept", async () => {
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([]);
    const created = record({draft: {...record().draft, title: "Crossing at dusk", entities: []}});
    const create = vi.spyOn(combatApi, "createWorldCombatEncounter").mockResolvedValue(created);
    const save = vi.spyOn(combatApi, "saveWorldCombatEncounter");
    mount();

    await userEvent.click(await screen.findByRole("button", {name: "Load sample"}));
    await userEvent.click(screen.getByRole("button", {name: "Next turn"}));
    expect(screen.getByText("Round 1 · Harbor Brute")).toBeVisible();
    expect(create).not.toHaveBeenCalled();
    expect(save).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("button", {name: "Create encounter from sample"}));
    await screen.findByText("Unsaved changes");
    expect(create).toHaveBeenCalledWith("elderwyld", {title: "Crossing at dusk", ruleset_id: "dnd5e.manual-tracking"});
    expect(save).not.toHaveBeenCalled();
  });

  it.each(["selection", "draft"])("retains the sample turn and retries against the same encounter when %s storage fails", async (failure) => {
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([]);
    const created = record({draft: {...record().draft, title: "Crossing at dusk", entities: []}});
    const create = vi.spyOn(combatApi, "createWorldCombatEncounter").mockResolvedValue(created);
    mount();

    await userEvent.click(await screen.findByRole("button", {name: "Load sample"}));
    await userEvent.click(screen.getByRole("button", {name: "Next turn"}));
    const failingKey = failure === "selection" ? combatSelectionKey("elderwyld") : combatRecoveryKey("elderwyld", created.encounter_id);
    const setItem = Storage.prototype.setItem;
    const store = vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
      if (key === failingKey) throw new Error("Storage quota exceeded");
      setItem.call(this, key, value);
    });
    await userEvent.click(screen.getByRole("button", {name: "Create encounter from sample"}));
    expect(await screen.findByRole("alert")).toHaveTextContent("Storage quota exceeded");
    expect(screen.getByText("Round 1 · Harbor Brute")).toBeVisible();
    store.mockRestore();

    await userEvent.click(screen.getByRole("button", {name: "Create encounter from sample"}));
    await screen.findByText("Unsaved changes");
    expect(create).toHaveBeenCalledTimes(1);
    expect(within(screen.getByRole("group", {name: "Combat turn controls"})).getByText("Harbor Brute")).toBeVisible();
  });

  it("creates a durable encounter, keeps edits local, then explicitly saves against its revision", async () => {
    const created = record({ draft: { ...record().draft, title: "New encounter", entities: [] } });
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([]);
    const createSpy = vi.spyOn(combatApi, "createWorldCombatEncounter").mockResolvedValue(created);
    const saveSpy = vi.spyOn(combatApi, "saveWorldCombatEncounter").mockResolvedValue(record({
      revision: 2,
      draft: { ...created.draft, title: "Night ambush" },
    }));

    mount();
    await screen.findByText(/No encounters yet/i);
    await userEvent.clear(screen.getByRole("textbox", { name: "New encounter title" }));
    await userEvent.type(screen.getByRole("textbox", { name: "New encounter title" }), "Night ambush");
    await userEvent.click(screen.getByRole("checkbox",{name:"Practice only"}));
    await userEvent.click(screen.getByRole("button", { name: "Create" }));

    const setup = await screen.findByText("…", {selector: "summary"});
    expect(setup.closest("details")).not.toHaveAttribute("open");
    await userEvent.click(setup);
    expect(setup.closest("details")).toHaveAttribute("open");
    expect(screen.getByRole("textbox", {name: "Encounter title"})).toHaveValue("New encounter");
    expect(createSpy).toHaveBeenCalledWith("elderwyld", { title: "Night ambush", ruleset_id: "dnd5e.manual-tracking" });

    await userEvent.clear(screen.getByLabelText("Encounter title"));
    await userEvent.type(screen.getByLabelText("Encounter title"), "Night ambush");
    expect(screen.getByText("Unsaved changes")).toBeInTheDocument();
    expect(saveSpy).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(saveSpy).toHaveBeenCalledWith(
      "elderwyld",
      created.encounter_id,
      1,
      { ...created.draft, title: "Night ambush" },
    ));
    expect(await screen.findByText("Saved · rev 2")).toBeInTheDocument();
  });

  it("ignores an earlier World A create response after an A→B→A switch without clearing the newer request", async () => {
    const staleCreate = deferred<CombatEncounterRecord>();
    const currentCreate = deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([]);
    const createSpy = vi.spyOn(combatApi, "createWorldCombatEncounter")
      .mockImplementationOnce(() => staleCreate.promise)
      .mockImplementationOnce(() => currentCreate.promise);
    const view = mount();

    await screen.findByText(/No encounters yet/i);
    await userEvent.click(screen.getByRole("checkbox",{name:"Practice only"}));
    await userEvent.click(screen.getByRole("button", { name: "Create" }));
    view.setWorld("conks-and-cons");
    await screen.findByText(/No encounters yet/i);
    view.setWorld("elderwyld");
    await screen.findByText(/No encounters yet/i);
    await userEvent.click(screen.getByRole("checkbox",{name:"Practice only"}));
    await userEvent.click(screen.getByRole("button", { name: "Create" }));
    expect(createSpy).toHaveBeenCalledTimes(2);

    staleCreate.resolve(record({ encounter_id: "stale-world-a" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Create" })).toBeDisabled());
    expect(screen.queryByLabelText("Encounter title")).not.toBeInTheDocument();

    currentCreate.resolve(record({
      encounter_id: "current-world-a",
      draft: { ...record().draft, title: "Current World A" },
    }));
    expect(await screen.findByLabelText("Encounter title")).toHaveValue("Current World A");
    expect(await screen.findByText("Saved · rev 1")).toBeInTheDocument();
  });

  it("ignores an earlier World A open response after an A→B→A switch without clearing the newer request", async () => {
    const staleOpen = deferred<CombatEncounterRecord>();
    const currentOpen = deferred<CombatEncounterRecord>();
    const worldARecord = record();
    const worldBRecord = record({
      world_id: "conks-and-cons",
      encounter_id: "d94ebf8a-7f0e-4ff2-a1b8-69916f6a79d1",
      draft: { ...record().draft, title: "Conks encounter" },
    });
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockImplementation(async (worldId) =>
      worldId === "elderwyld" ? [worldARecord] : [worldBRecord]);
    const openSpy = vi.spyOn(combatApi, "getAnyWorldCombatEncounter")
      .mockImplementationOnce(() => staleOpen.promise)
      .mockImplementationOnce(() => currentOpen.promise);
    const view = mount();

    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), worldARecord.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));

    view.setWorld("conks-and-cons");
    await screen.findByRole("option", { name: "Conks encounter · rev 1" });
    view.setWorld("elderwyld");
    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), worldARecord.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    expect(openSpy).toHaveBeenCalledTimes(2);

    staleOpen.resolve(record({ draft: { ...record().draft, title: "Stale World A" } }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Open" })).toBeDisabled());
    expect(screen.queryByLabelText("Encounter title")).not.toBeInTheDocument();

    currentOpen.resolve(record({ draft: { ...record().draft, title: "Current World A" } }));
    expect(await screen.findByLabelText("Encounter title")).toHaveValue("Current World A");
  });

  it("autosaves later edits against the acknowledged revision", async () => {
    const initial = record();
    const pendingSave = deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter").mockResolvedValue(initial);
    const saveSpy = vi.spyOn(combatApi, "saveWorldCombatEncounter").mockReturnValue(pendingSave.promise);
    mount();

    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), initial.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    const title = await screen.findByLabelText("Encounter title");
    await userEvent.clear(title);
    await userEvent.type(title, "Submitted title");

    await waitFor(() => expect(saveSpy).toHaveBeenCalledWith(
      "elderwyld", initial.encounter_id, 1, { ...initial.draft, title: "Submitted title" },
    ), {timeout: 2500});

    await userEvent.clear(title);
    await userEvent.type(title, "Newer edit while saving");
    saveSpy.mockImplementation(async (_world, _id, revision, draft) => record({revision: revision + 1, draft}));
    pendingSave.resolve(record({
      revision: 2,
      draft: { ...initial.draft, title: "Submitted title" },
    }));

    await waitFor(() => expect(screen.getByLabelText("Encounter title")).toHaveValue("Newer edit while saving"));
    expect(screen.getByText("Unsaved changes")).toBeInTheDocument();
    await screen.findByText("Saved · rev 3", {}, {timeout: 2500});
    expect(saveSpy).toHaveBeenCalledTimes(2);
    expect(saveSpy).toHaveBeenLastCalledWith("elderwyld", initial.encounter_id, 2,
      {...initial.draft, title: "Newer edit while saving"});
  });

  it("ignores a stale World A reload after an A→B→A switch", async () => {
    const staleReload = deferred<CombatEncounterRecord>();
    const initial = record();
    const worldBRecord = record({
      world_id: "conks-and-cons",
      encounter_id: "d94ebf8a-7f0e-4ff2-a1b8-69916f6a79d1",
      draft: { ...record().draft, title: "Conks encounter" },
    });
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockImplementation(async (worldId) =>
      worldId === "elderwyld" ? [initial] : [worldBRecord]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter")
      .mockResolvedValueOnce(initial)
      .mockReturnValueOnce(staleReload.promise)
      .mockResolvedValueOnce(record({ draft: { ...initial.draft, title: "Current World A" } }));
    vi.spyOn(combatApi, "saveWorldCombatEncounter").mockRejectedValue(
      new Error("Combat encounter changed since it was opened; reload before saving"),
    );
    const view = mount();

    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), initial.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    const title = await screen.findByLabelText("Encounter title");
    await userEvent.clear(title);
    await userEvent.type(title, "Local edit");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByRole("button", { name: "Reload latest revision" });
    await userEvent.click(screen.getByRole("button", { name: "Reload latest revision" }));

    view.setWorld("conks-and-cons");
    await screen.findByRole("option", { name: "Conks encounter · rev 1" });
    view.setWorld("elderwyld");
    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), initial.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    expect(await screen.findByLabelText("Encounter title")).toHaveValue("Current World A");

    staleReload.resolve(record({ draft: { ...initial.draft, title: "Stale reload" } }));
    await waitFor(() => expect(screen.getByLabelText("Encounter title")).toHaveValue("Current World A"));
  });

  it("preserves a stale-write conflict and offers explicit reload", async () => {
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([record()]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter").mockResolvedValue(record());
    vi.spyOn(combatApi, "saveWorldCombatEncounter").mockRejectedValue(new Error("Combat encounter changed since it was opened; reload before saving"));

    mount();
    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), record().encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    await screen.findAllByText("Geomantic Drake");
    await userEvent.clear(screen.getByLabelText("Encounter title"));
    await userEvent.type(screen.getByLabelText("Encounter title"), "Changed locally");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/changed since it was opened/i);
    expect(screen.getByRole("button", { name: "Reload latest revision" })).toBeInTheDocument();
    expect(screen.getByLabelText("Encounter title")).toHaveValue("Changed locally");
  });

  it("locks encounter edits while reloading the latest revision", async () => {
    const initial = record();
    const pendingReload = deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter")
      .mockResolvedValueOnce(initial)
      .mockReturnValueOnce(pendingReload.promise);
    vi.spyOn(combatApi, "saveWorldCombatEncounter").mockRejectedValue(
      new Error("Combat encounter changed since it was opened; reload before saving"),
    );

    mount();
    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), initial.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    const title = await screen.findByLabelText("Encounter title");
    await userEvent.clear(title);
    await userEvent.type(title, "Local edit");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByRole("alert");
    await userEvent.click(screen.getByRole("button", { name: "Reload latest revision" }));

    expect(title).toBeDisabled();
    expect(screen.getByLabelText("Notes for Geomantic Drake")).toBeDisabled();
    await userEvent.type(title, "Late edit");
    expect(title).toHaveValue("Local edit");

    pendingReload.resolve(record({
      revision: 2,
      draft: { ...initial.draft, title: "Server latest" },
    }));
    await waitFor(() => expect(screen.getByLabelText("Encounter title")).toHaveValue("Server latest"));
    expect(await screen.findByText("Saved · rev 2")).toBeInTheDocument();
    expect(screen.queryByText("Unsaved changes")).not.toBeInTheDocument();
  });

  it("ignores locked balances that arrive while unlocking the same recorded turn",async()=>{
    const sheet={pc_id:"p",operation_id:crypto.randomUUID(),revision:1,digest:"a".repeat(64),
      created_at:"",sheet:fromFields([{CharacterName:"Pilot","CLASS  LEVEL":"Pilot 6"}])};
    const initial=record();
    const pc=playerActor(sheet,"w");
    Object.assign(initial.draft,{round:8,active_turn_entity_id:pc.id,round_start_entity_id:pc.id,entities:[pc],
      effects:{cursor:1,processed:2,active:[],pending:[],recent:[],review_summons:[],
        history:{version:1,stream:"bath",intervals:[],decisions:[],ticks:[8,9].map(number=>({
          actor:pc.id,id:"tick-"+number,kind:"turn.start",number}))}}});
    localStorage.setItem(combatSelectionKey(initial.world_id),initial.encounter_id);
    vi.spyOn(combatApi,"listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi,"getAnyWorldCombatEncounter").mockResolvedValue(initial);
    vi.spyOn(playersApi,"roster").mockResolvedValue({native_world_id:"w",sheets:[sheet]} as playersApi.Catalog);
    vi.spyOn(playersApi,"readCharacter").mockResolvedValue(null);
    const previous=deferred<Awaited<ReturnType<typeof combatApi.turnAllowances>>>();
    const read=vi.spyOn(combatApi,"turnAllowances").mockReturnValueOnce(previous.promise)
      .mockRejectedValueOnce(Error("Disconnected"));
    const pending=deferred<CombatEncounterRecord>();
    const save=vi.spyOn(combatApi,"saveWorldCombatEncounter").mockReturnValue(pending.promise);
    mount(undefined,true);
    fireEvent.click(await screen.findByLabelText("Open player sheet for Pilot"));
    await waitFor(()=>expect(read).toHaveBeenCalledTimes(1));
    const hold="Unlock this turn to make changes.";
    expect(screen.getByText(hold)).toBeVisible();
    fireEvent.click(screen.getByRole("button",{name:"Unlock this turn to make changes"}));
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(1));
    await act(async()=>previous.resolve({active:true,replay:true,hold,magic:null,paid:null,
      attacks:0,locked:[],balances:[],rulings:[]}));
    expect(screen.queryByText(hold)).toBeNull();
    expect(screen.getByText("Waiting for the turn to save…")).toBeVisible();
    pending.resolve({...initial,revision:2,draft:save.mock.calls[0][3]});
    expect(await screen.findByText("Reopen sheet to check turn")).toBeVisible();
    expect(screen.queryByText(hold)).toBeNull();
    expect(read).toHaveBeenLastCalledWith(initial.world_id,initial.encounter_id,2,pc.id);
  });

  it("submits a pinned player's turn without the text-edit delay and waits for acknowledgement", async()=>{
    const sheet={pc_id:"p",operation_id:crypto.randomUUID(),revision:1,digest:"a".repeat(64),
      created_at:"",sheet:fromFields([{CharacterName:"Pilot","CLASS  LEVEL":"Pilot 6"}])};
    const initial=record();
    const pc=playerActor(sheet,"w");
    const other={...pc,id:"other",name:"Other",order:2,player_sheet:{...pc.player_sheet!,pc_id:"other",operation_id:crypto.randomUUID()}};
    initial.draft.entities=[pc,other];
    initial.draft.active_turn_entity_id=pc.id;
    initial.draft.round_start_entity_id=pc.id;
    localStorage.setItem(combatSelectionKey(initial.world_id),initial.encounter_id);
    vi.spyOn(combatApi,"listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi,"getAnyWorldCombatEncounter").mockResolvedValue(initial);
    vi.spyOn(playersApi,"roster").mockResolvedValue({native_world_id:"w",sheets:[sheet]} as playersApi.Catalog);
    vi.spyOn(playersApi,"readCharacter").mockResolvedValue(null);
    const read=vi.spyOn(combatApi,"turnAllowances").mockReturnValue(new Promise(()=>{}));
    const pending=deferred<CombatEncounterRecord>();
    const next=deferred<CombatEncounterRecord>();
    const save=vi.spyOn(combatApi,"saveWorldCombatEncounter").mockReturnValueOnce(pending.promise).mockReturnValue(next.promise);
    mount(undefined,true);
    fireEvent.click(await screen.findByLabelText("Open player sheet for Pilot"));
    await waitFor(()=>expect(read).toHaveBeenCalledTimes(1));
    vi.useFakeTimers();
    try{
      fireEvent.click(screen.getByLabelText("Set Other as current actor"));
      act(()=>vi.advanceTimersByTime(1));
      expect(save).toHaveBeenCalledTimes(1);
      expect(save.mock.calls[0][3].active_turn_entity_id).toEqual(other.id);
      fireEvent.click(screen.getByLabelText("Set Pilot as current actor"));
      expect(read).toHaveBeenCalledTimes(1);
    }finally{vi.useRealTimers()}
    expect(await screen.findByText("Waiting for the turn to save…")).toBeVisible();
    pending.resolve({...initial,revision:2,draft:save.mock.calls[0][3]});
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(2));
    expect(read).toHaveBeenCalledTimes(1);
    expect(save.mock.calls[1][3].active_turn_entity_id).toEqual(pc.id);
    next.resolve({...initial,revision:3,draft:save.mock.calls[1][3]});
    await waitFor(()=>expect(read).toHaveBeenLastCalledWith(initial.world_id,initial.encounter_id,3,pc.id));
  });

  it("starts the turn pointer at the first living combatant and advances the round on wrap", async () => {
    const guard = { ...entity, id: "guard-2", name: "Longbow Guard", order: 2, init: 11 };
    const fallen = { ...entity, id: "guard-3", name: "Fallen Guard", order: 3, init: 7, defeated: true };
    const initial = record({ draft: {
      ...record().draft,
      round: 1,
      active_turn_entity_id: null,
      round_start_entity_id: null,
      entities: [entity, guard, fallen],
    } });
    vi.spyOn(combatApi, "listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi, "getAnyWorldCombatEncounter").mockResolvedValue(initial);
    const saveSpy = vi.spyOn(combatApi, "saveWorldCombatEncounter").mockResolvedValue({
      ...initial,
      revision: 2,
      draft: { ...initial.draft, round: 2, active_turn_entity_id: "drake-1", round_start_entity_id: "drake-1" },
    });

    mount();
    await screen.findByRole("option", { name: "Mireward Gate · rev 1" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Encounter" }), initial.encounter_id);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));

    const drakeRow = await screen.findByRole("row", { name: /Geomantic Drake/ });
    const guardRow = screen.getByRole("row", { name: /Longbow Guard/ });
    await userEvent.click(screen.getByRole('button',{name:'Defeated (1)'}));
    const fallenRow = screen.getByRole("row", { name: /Fallen Guard/ });
    const roundValue = () => screen.getByText("Round").parentElement;
    await userEvent.click(screen.getByRole("button", { name: "Next turn" }));
    expect(drakeRow).toHaveClass("combat-roster-active-row");
    expect(roundValue()).toHaveTextContent("1");

    await userEvent.click(screen.getByRole("button", { name: "Next turn" }));
    expect(guardRow).toHaveClass("combat-roster-active-row");
    expect(fallenRow).not.toHaveClass("combat-roster-active-row");

    await userEvent.click(screen.getByRole("button", { name: "Next turn" }));
    expect(drakeRow).toHaveClass("combat-roster-active-row");
    expect(roundValue()).toHaveTextContent("2");
    expect(within(fallenRow).getByLabelText("Set Fallen Guard as current actor")).toBeDisabled();

    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saveSpy).toHaveBeenCalledWith(
      "elderwyld",
      initial.encounter_id,
      1,
      expect.objectContaining({
        round: 2,
        active_turn_entity_id: "drake-1",
        round_start_entity_id: "drake-1",
      }),
    ));
  });
  it("refuses a 101st actor while preserving other draft edits and a valid Save", async () => {
    const initial = record({draft:{...record().draft, active_turn_entity_id:"guard-0",round_start_entity_id:"guard-0",
      entities:Array.from({length:100},(_,index)=>({...entity,id:`guard-${index}`,name:`Guard ${index}`,order:index+1}))}});
    vi.spyOn(combatApi,"listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi,"getAnyWorldCombatEncounter").mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,"saveWorldCombatEncounter").mockImplementation(async (_world,_id,_revision,draft)=>({...initial,draft,revision:2}));
    mount();await screen.findByRole("option",{name:"Mireward Gate · rev 1"});
    await userEvent.selectOptions(screen.getByRole("combobox",{name:"Encounter"}),initial.encounter_id);
    await userEvent.click(screen.getByRole("button",{name:"Open"}));
    fireEvent.change(await screen.findByLabelText("Encounter title"),{target:{value:"Keep this edit"}});
    fireEvent.click(screen.getByText("＋ Add combatant"));
    const picker=within(screen.getByRole('dialog',{name:'Add combatants'}));
    fireEvent.change(picker.getByLabelText("Search combatants"),{target:{value:"Overflow actor"}});
    expect(picker.getByRole("button",{name:"Add custom Overflow actor"})).toBeDisabled();
    expect(picker.getByRole("status")).toHaveTextContent("encounter is full");
    await userEvent.click(screen.getByRole("button",{name:"Save"}));
    expect(save).toHaveBeenCalledOnce();expect(save.mock.calls[0][3].entities).toHaveLength(100);
    expect(save.mock.calls[0][3].title).toBe("Keep this edit");
  });

  it("refuses oversized snapshot copies before append and preserves edits and assembly inputs", async () => {
    const initial = record();
    vi.spyOn(combatApi,"listWorldCombatEncounterPicker").mockResolvedValue([initial]);
    vi.spyOn(combatApi,"getAnyWorldCombatEncounter").mockResolvedValue(initial);
    const target={managed_world_id:'elderwyld',native_world_id:'native-world',binding_version:1,graph_revision_id:'head',node_id:'keeper',label:'Keeper',kind:'npc',role:'',campaign_scope:null};
    vi.spyOn(liveApi,"listWorldCreatures").mockResolvedValue({schema:'dmb_native_world_creatures_v1',managed_world_id:'elderwyld',native_world_id:'native-world',binding_version:1,
      revision_id:'head',completeness:'complete',targets:[target]});
    vi.spyOn(liveApi,"listWorldMechanicsAssociations").mockResolvedValue([{association_id:'one',version:1,request:{target}} as WorldMechanicsAssociation]);
    const snapshot={association_id:'one',association_version:1,target,resource:{definition:{identity:{name:'Keeper'}},provenance:{description:'x'.repeat(40000)}}} as unknown as CombatMechanicsSnapshot;
    vi.spyOn(combatApi,"previewWorldCombatMechanics").mockResolvedValue(snapshot);
    const save=vi.spyOn(combatApi,"saveWorldCombatEncounter").mockImplementation(async(_world,_id,_revision,draft)=>({...initial,revision:2,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const title=await screen.findByLabelText("Encounter title");
    await userEvent.clear(title);await userEvent.type(title,'Prior local edit');
    await userEvent.click(screen.getByText('＋ Add combatant'));
    await userEvent.click(screen.getByText('Configure before adding'));
    await userEvent.click(screen.getByRole('checkbox',{name:'Include other World creatures'}));
    await userEvent.click(await screen.findByRole('button',{name:'Keeper npc · World · keeper'}));
    await userEvent.click(screen.getByRole('button',{name:'Load associated mechanics'}));
    await screen.findByText('Exact saved mechanics loaded. You can edit AC and HP before adding.');
    await userEvent.clear(screen.getByLabelText('Combatant copies'));await userEvent.type(screen.getByLabelText('Combatant copies'),'20');
    await userEvent.click(screen.getByRole('button',{name:'Add',exact:true}));
    expect(await screen.findByRole('alert')).toHaveTextContent('700 KiB');
    expect(title).toHaveValue('Prior local edit');expect(screen.getByLabelText('Combatant name')).toHaveValue('Keeper');
    expect(screen.getByLabelText('Combatant copies')).toHaveValue(20);
    expect(screen.queryByRole('textbox',{name:'Notes for Keeper 1'})).toBeNull();
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(1),{timeout:2500});
    expect(save.mock.calls[0][3].title).toBe('Prior local edit');expect(save.mock.calls[0][3].entities).toHaveLength(1);
    await userEvent.clear(screen.getByLabelText('Combatant copies'));await userEvent.type(screen.getByLabelText('Combatant copies'),'1');
    await userEvent.click(screen.getByRole('button',{name:'Add',exact:true}));
    expect(await screen.findByLabelText('Notes for Keeper')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it("keeps unsaved edits through tool unmount and explicitly recovers the same encounter",async()=>{
    const initial=record();vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,_revision,draft)=>({...initial,revision:2,draft}));
    const first=mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const notes=await screen.findByLabelText('Notes for Geomantic Drake');await userEvent.clear(notes);await userEvent.type(notes,'Retained local notes');
    fireEvent.change(screen.getByLabelText('AC for Geomantic Drake'),{target:{value:'19'}});
    fireEvent.change(screen.getByLabelText('Maximum HP for Geomantic Drake'),{target:{value:'120'}});
    first.unmount();mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    expect(screen.getByRole('combobox',{name:'Encounter'})).toHaveValue(initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const recover=await screen.findByRole('button',{name:'Recover local Combat draft'});
    expect(screen.getByLabelText('Notes for Geomantic Drake')).toHaveValue('Guards the pass');expect(save).not.toHaveBeenCalled();
    expect(screen.getByLabelText('AC for Geomantic Drake')).toHaveValue('15');
    expect(screen.getByLabelText('Maximum HP for Geomantic Drake')).toHaveValue('76');
    await userEvent.click(recover);expect(screen.getByLabelText('Notes for Geomantic Drake')).toHaveValue('Retained local notes');
    expect(screen.getByLabelText('AC for Geomantic Drake')).toHaveValue('19');
    expect(screen.getByLabelText('Maximum HP for Geomantic Drake')).toHaveValue('120');
    await userEvent.click(screen.getByRole('button',{name:'Save'}));await screen.findByText('Saved · rev 2');
    expect(save.mock.calls[0][3].entities[0].notes).toBe('Retained local notes');
    expect(save.mock.calls[0][3].entities[0]).toMatchObject({ac:19,max_hp:120,hp:76});
  });
  it("reconciles a lost Save acknowledgement without reposting or dropping later edits",async()=>{
    const initial=record();const pending=deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    const get=vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockReturnValueOnce(pending.promise)
      .mockImplementation(async(_world,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    const first=mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const title=await screen.findByLabelText('Encounter title');await userEvent.clear(title);await userEvent.type(title,'Submitted');
    await userEvent.click(screen.getByRole('button',{name:'Save'}));await waitFor(()=>expect(save).toHaveBeenCalledTimes(1));
    const submitted=save.mock.calls[0][3];await userEvent.clear(title);await userEvent.type(title,'Later edits');
    pending.reject(new Error('Connection lost'));await screen.findByRole('alert');first.unmount();
    get.mockResolvedValue({...initial,revision:2,draft:submitted});mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await screen.findByText('The submitted Save is committed. Later local edits remain available to recover.');
    expect(save).toHaveBeenCalledTimes(1);await userEvent.click(screen.getByRole('button',{name:'Recover local Combat draft'}));
    expect(screen.getByLabelText('Encounter title')).toHaveValue('Later edits');
    await userEvent.click(screen.getByRole('button',{name:'Save'}));await screen.findByText('Saved · rev 3');
    expect(save.mock.calls[1][2]).toBe(2);expect(save.mock.calls[1][3].title).toBe('Later edits');
  });
  it('waits for valid initiative before autosaving the roster', async () => {
    const initial = record({...record(), draft: {...record().draft, entities: [entity]}});
    vi.spyOn(combatApi, 'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi, 'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save = vi.spyOn(combatApi, 'saveWorldCombatEncounter').mockImplementation(async (_world, _id, revision, draft) =>
      record({revision: revision + 1, draft}));
    mount();
    await screen.findByRole('option', {name: 'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox', {name: 'Encounter'}), initial.encounter_id);
    await userEvent.click(screen.getByRole('button', {name: 'Open'}));
    const initiative = await screen.findByLabelText('Initiative for Geomantic Drake');
    fireEvent.change(initiative, {target: {value: '1000'}});
    expect(screen.getByRole('button', {name: 'Save'})).toBeDisabled();
    await new Promise(resolve => setTimeout(resolve, 800));
    expect(save).not.toHaveBeenCalled();
    fireEvent.change(initiative, {target: {value: '18'}});
    await screen.findByText('Saved · rev 2', {}, {timeout: 2500});
    expect(save).toHaveBeenCalledTimes(1);
  });

  it("refuses local changes when browser recovery storage fails",async()=>{
    const initial=record();vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const title=await screen.findByLabelText('Encounter title');vi.spyOn(Storage.prototype,'setItem').mockImplementationOnce(()=>{throw new Error('Storage quota exceeded');});
    await userEvent.type(title,'x');expect(await screen.findByRole('alert')).toHaveTextContent('Storage quota exceeded');expect(title).toHaveValue('Mireward Gate');
    expect(screen.getByRole('button',{name:'Save'})).toBeDisabled();
    const save = vi.spyOn(combatApi, 'saveWorldCombatEncounter').mockImplementation(async (_world, _id, revision, draft) =>
      record({revision: revision + 1, draft}));
    fireEvent.change(title, {target: {value: 'Goblin '}});
    expect(screen.queryByRole('alert')).toBeNull();
    await new Promise(resolve => setTimeout(resolve, 800));
    expect(save).not.toHaveBeenCalled();
    fireEvent.change(title, {target: {value: 'Goblin camp'}});
    await screen.findByText('Saved · rev 2', {}, {timeout: 2500});
    expect(save).toHaveBeenCalledTimes(1);
  });

  it("refuses a second local editor and recovers only after the first view closes",async()=>{
    const initial=record();vi.spyOn(selectedWorld,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'elderwyld',name:'Elderwyld',documentId:null});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const first=render(<CombatRosterModule/>),second=render(<CombatRosterModule/>);
    const a=within(first.container),b=within(second.container);
    await a.findByRole('option',{name:'Mireward Gate · rev 1'});await b.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(a.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);await userEvent.click(a.getByRole('button',{name:'Open'}));
    const notes=await a.findByLabelText('Notes for Geomantic Drake');await userEvent.clear(notes);await userEvent.type(notes,'First view recovery');
    await userEvent.selectOptions(b.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);await userEvent.click(b.getByRole('button',{name:'Open'}));
    expect(await b.findByRole('alert')).toHaveTextContent('another view');expect(a.getByLabelText('Notes for Geomantic Drake')).toHaveValue('First view recovery');
    first.unmount();await userEvent.click(b.getByRole('button',{name:'Open'}));
    await userEvent.click(await b.findByRole('button',{name:'Recover local Combat draft'}));
    expect(b.getByLabelText('Notes for Geomantic Drake')).toHaveValue('First view recovery');
  });

  it.each([false,true])("keeps an unconfirmed Save retryable when later local edits equal the original base (standalone=%s)",async standalone=>{
    const toolbar = standalone ? document.createElement("div") : undefined;
    if (toolbar) document.body.append(toolbar);
    try {
    const initial=record(),pending=deferred<CombatEncounterRecord>();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockReturnValueOnce(pending.promise)
      .mockImplementation(async(_world,_id,_revision,draft)=>({...initial,revision:2,draft}));
    mount(toolbar);await screen.findByRole('option',{name:'Mireward Gate · rev 1'});await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const title=await screen.findByLabelText('Encounter title');await userEvent.clear(title);await userEvent.type(title,'Submitted edit');
    await userEvent.click(screen.getByRole('button',{name:'Save'}));await waitFor(()=>expect(save).toHaveBeenCalledTimes(1));
    const submitted=save.mock.calls[0][3];await userEvent.clear(title);await userEvent.type(title,initial.draft.title);
    pending.reject(new Error('Connection lost'));await screen.findByRole('alert');
    expect(screen.getByText('Save outcome unconfirmed · exact request retained')).toBeInTheDocument();
    expect(screen.getByRole('button',{name:standalone?'Retry Save':'Save'})).toBeEnabled();
    await userEvent.click(screen.getByText("…", {selector: 'summary'}));
    expect(screen.getByRole('button',{name:'Revert'})).toBeEnabled();
    await userEvent.click(screen.getByRole('button',{name:standalone?'Retry Save':'Save'}));await waitFor(()=>expect(save).toHaveBeenCalledTimes(2));
    expect(save.mock.calls[1][2]).toBe(1);expect(save.mock.calls[1][3]).toEqual(submitted);
    await screen.findByText(standalone?'Unsaved':'Unsaved changes');expect(title).toHaveValue(initial.draft.title);
    } finally { toolbar?.remove(); }
  });

  it('persists a thaw without reviving the defeated actor',async()=>{
    const fallen={...entity,id:'fallen',name:'Fallen guard',order:2,defeated:true,hp:0,conditions:['Frozen statue until thawed']};
    let stored=record({draft:{...record().draft,entities:[entity,fallen]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockImplementation(async()=>[stored]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockImplementation(async()=>stored);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>{
      stored={...stored,revision:revision+1,draft};
      return stored;
    });
    async function reopen(){
      const view=mount();
      await screen.findByRole('option',{name:'Mireward Gate · rev '+stored.revision});
      await userEvent.selectOptions(screen.getByLabelText('Encounter'),stored.encounter_id);
      await userEvent.click(screen.getByRole('button',{name:'Open'}));
      const toggle=await screen.findByRole('button',{name:'Defeated (1)'});
      if(!screen.queryByLabelText('Restore Fallen guard'))await userEvent.click(toggle);
      await screen.findByLabelText('Restore Fallen guard');
      return view;
    }
    const first=await reopen();
    await userEvent.click(screen.getByLabelText('Remove Frozen statue until thawed from Fallen guard'));
    await userEvent.click(screen.getByRole('button',{name:'Save'}));
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(1));
    first.unmount();
    await reopen();
    expect(stored.draft.entities[1]).toMatchObject({hp:0,defeated:true,conditions:[]});
    expect(screen.queryByText('Frozen statue until thawed')).toBeNull();
  });

  it("removes the active actor without advancing the round, skips defeated successors and cleans groups", async () => {
    const fallen = {...entity,id:'fallen',name:'Fallen guard',order:2,defeated:true};
    const guard = {...entity,id:'guard',name:'Living guard',order:3};
    const initial=record({draft:{...record().draft,round:7,entities:[entity,fallen,guard],
      groups:[{group_key:'patrol',label:'Patrol',statblock_path:null,member_ids:[entity.id,fallen.id],collapsed:false},
        {group_key:'watch',label:'Watch',statblock_path:null,member_ids:[guard.id],collapsed:true}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await userEvent.click(screen.getByRole('button',{name:'Remove Geomantic Drake from encounter draft'}));
    expect(screen.queryByLabelText('HP for Geomantic Drake')).not.toBeInTheDocument();
    expect(screen.getByRole('row',{name:/Living guard/})).toHaveClass('combat-roster-active-row');
    expect(screen.getByText('Round').parentElement).toHaveTextContent('7');
    await userEvent.click(screen.getByRole('button',{name:'Defeated (1)'}));
    await userEvent.click(screen.getByRole('button',{name:'Remove Fallen guard from encounter draft'}));
    await userEvent.click(screen.getByRole('button',{name:'Save'}));
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(1));
    const saved=save.mock.calls[0][3];
    expect(saved.entities).toEqual([{...guard,order:1}]);
    expect(saved.groups).toEqual([initial.draft.groups[1]]);
    expect(saved).toMatchObject({round:7,active_turn_entity_id:guard.id,round_start_entity_id:null,provenance:initial.draft.provenance});
    await screen.findByText('Saved · rev 2');
    await userEvent.click(screen.getByRole('button',{name:'Remove Living guard from encounter draft'}));
    await userEvent.click(screen.getByRole('button',{name:'Save'}));
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(2));
    expect(save.mock.calls[1][3]).toMatchObject({entities:[],groups:[],active_turn_entity_id:null,round_start_entity_id:null,round:7});
  });

  it("recovers a removed inactive actor's draft and Revert restores the saved roster", async () => {
    const guard={...entity,id:'guard',name:'Living guard',order:2};
    const initial=record({draft:{...record().draft,entities:[entity,guard]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    const first=mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await userEvent.click(screen.getByRole('button',{name:'Remove Living guard from encounter draft'}));
    expect(screen.getByRole('row',{name:/Geomantic Drake/})).toHaveClass('combat-roster-active-row');
    first.unmount();mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await userEvent.click(await screen.findByRole('button',{name:'Recover local Combat draft'}));
    expect(screen.queryByLabelText('HP for Living guard')).not.toBeInTheDocument();
    await userEvent.click(screen.getByText("…", {selector: "summary"}));
    await userEvent.click(screen.getByRole('button',{name:'Revert'}));
    expect(screen.getByLabelText('HP for Living guard')).toHaveValue('76');
    await userEvent.click(screen.getByRole('button',{name:'Remove Living guard from encounter draft'}));
    await userEvent.click(screen.getByRole('button',{name:'Save'}));
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(1));
    expect(save.mock.calls[0][3]).toMatchObject({entities:[entity],active_turn_entity_id:entity.id,round_start_entity_id:entity.id,round:1});
  });

  it.each(['storage','pending'] as const)("refuses removal when %s protection prevents a recoverable edit", async (mode) => {
    const initial=record();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockRejectedValue(new Error('Connection lost'));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await screen.findByLabelText('HP for Geomantic Drake');
    if(mode==='storage') vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Storage quota exceeded');});
    else {
      fireEvent.change(screen.getByLabelText('Encounter title'),{target:{value:'Changed title'}});
      await userEvent.click(screen.getByRole('button',{name:'Save'}));
      await screen.findByRole('alert');
    }
    await userEvent.click(screen.getByRole('button',{name:'Remove Geomantic Drake from encounter draft'}));
    expect(await screen.findByRole('alert')).toHaveTextContent(mode==='storage'?'Storage quota exceeded':'previous Save outcome is unknown');
    expect(screen.getByLabelText('HP for Geomantic Drake')).toHaveValue('76');
  });

  it("reopens its already-open clean encounter without a false other-view refusal", async () => {
    const initial=record();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    const get=vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await screen.findByLabelText('HP for Geomantic Drake');
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await waitFor(()=>expect(get).toHaveBeenCalledTimes(2));
    expect(await screen.findByLabelText('HP for Geomantic Drake')).toHaveValue('76');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('locks shared tracker controls during adoption then saves tracker edits against the adopted revision',async()=>{
    const {webcrypto}=await import('node:crypto');vi.stubGlobal('crypto',webcrypto);
    try {
      const resource=(await import('../../../../../tests/fixtures/statblocks/v1/exact-revision-response.json')).default;
      const locator={provider:'dungeonmind' as const,statblock_id:resource.statblock_id,revision_id:resource.revision_id,
        contract:resource.contract,contract_version:resource.contract_version,definition_digest:resource.definition_digest};
      const snapshot={origin:'world_accepted_mechanics_v1',managed_world_id:'elderwyld',draft_id:'22222222-2222-4222-8222-222222222222',draft_version:3,
        acceptance_operation_id:'accept-one',acceptance_request_digest:'sha256:'+'a'.repeat(64),accepted_from_draft_version:1,accepted_from_candidate_id:null,
        locator,resource,snapshot_digest:'sha256:'+'b'.repeat(64)} as CombatMechanicsSnapshot;
      const sibling={...entity,id:'watch',name:'Watch guard',order:2};
      const initial=record();initial.draft.entities=[{...entity,mechanics_snapshot:snapshot},sibling];
      const override={origin:'buddy_saved_mechanics_override_v1' as const,managed_world_id:'elderwyld',draft_id:'22222222-2222-4222-8222-222222222222',
        origin_acceptance_operation_id:'accept-one',revision_operation_id:null,locator,resource,snapshot_digest:'sha256:'+'c'.repeat(64)};
      const committed={...initial,revision:2,draft:{...initial.draft,entities:[{...initial.draft.entities[0],mechanics_snapshot:override},sibling]}};
      vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
      vi.spyOn(combatApi,'listAcceptedCombatMechanics').mockResolvedValue({choices:[{name:'Drake source',draft_id:override.draft_id,draft_version:3}],nextOffset:null});
      vi.spyOn(liveApi,'listSavedMechanicsVersions').mockResolvedValue({world_id:'elderwyld',draft_id:override.draft_id,name:'Drake',original:locator,operations:[],pending:null,next_offset:null});
      vi.spyOn(combatApi,'previewSavedCombatMechanics').mockResolvedValue({snapshot:override,armor_class:15,hit_points:68});
      const pending=deferred<import('../../combat/combatTypes').MechanicsAdoptionOutcome>();
      const adopt=vi.spyOn(combatApi,'adoptCombatMechanics').mockReturnValue(pending.promise);
      mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
      await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);await userEvent.click(screen.getByRole('button',{name:'Open'}));
      await userEvent.click(screen.getByText("…", {selector: 'summary'}));
      await userEvent.click(await screen.findByRole('button',{name:'Find saved creatures'}));await userEvent.click(await screen.findByRole('button',{name:'Drake source'}));
      await userEvent.click(await screen.findByRole('button',{name:'Preview exact version'}));await userEvent.click(await screen.findByLabelText('Select Geomantic Drake (1)'));
      await userEvent.click(screen.getByRole('button',{name:'Use version for selected actors'}));
      await waitFor(()=>expect(screen.getByLabelText('HP for Geomantic Drake')).toBeDisabled());expect(screen.getByRole('button',{name:'Next turn'})).toBeDisabled();
      expect(screen.getByLabelText('Move Geomantic Drake later')).toBeDisabled();
      const body=adopt.mock.calls[0][2],{adoptionRequestDigest}=await import('../../combat/CombatMechanicsAdoptionRecovery');
      pending.resolve({receipt:{schema:'dmb_combat_mechanics_adoption_receipt_v1',operation_id:body.operation_id,world_id:'elderwyld',encounter_id:initial.encounter_id,
        request_digest:await adoptionRequestDigest({schema:'dmb_pending_combat_adoption_v1',worldId:'elderwyld',encounterId:initial.encounter_id,request:body,afterDigest:override.snapshot_digest}),
        state:'applied',source:locator,expected_revision:1,committed_revision:2,created_at:'2026-10-22T00:00:00Z',transitions:[{actor_id:entity.id,before_snapshot_digest:snapshot.snapshot_digest,
          after_snapshot_digest:override.snapshot_digest,ac_policy:'keep',hp_policy:'keep',before_ac:15,after_ac:15,before_hp:76,after_hp:76,before_max_hp:76,after_max_hp:76}]},encounter:committed,advanced_since_apply:false});
      await screen.findByText('Selected actors now use this exact version. Other actors and World associations are unchanged.');
      await waitFor(()=>{
        expect(screen.getByLabelText('HP for Geomantic Drake')).toBeEnabled();
        expect(screen.getByLabelText('Move Geomantic Drake later')).toBeEnabled();
      });
      expect(screen.getByLabelText('HP for Geomantic Drake')).toHaveValue('76');
      const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_id,_rev,draft)=>({...committed,revision:3,draft}));
      fireEvent.change(screen.getByLabelText('HP for Geomantic Drake'),{target:{value:'55'}});await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
      await waitFor(()=>expect(save).toHaveBeenCalled());expect(save.mock.calls[0][2]).toBe(2);
      expect(save.mock.calls[0][3].entities[0].mechanics_snapshot).toEqual(override);
    }finally{vi.unstubAllGlobals();}
  });

  it('opens scoped scene encounter directly and never uses the World selection fallback',async()=>{
    vi.spyOn(selectedWorld,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'elderwyld',name:'Elderwyld',documentId:null});
    const list=vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([]);
    const get=vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(record());
    localStorage.setItem(combatSelectionKeyForTest(),'unrelated-fight');
    const view=render(<CombatRosterModule scope={{worldId:'elderwyld',encounterId:record().encounter_id,label:'Gate · prepared encounter'}}/>);
    await screen.findByLabelText('HP for Geomantic Drake');
    expect(get).toHaveBeenCalledWith('elderwyld',record().encounter_id);expect(list).not.toHaveBeenCalled();
    expect(screen.queryByLabelText('Encounter',{exact:true})).not.toBeInTheDocument();expect(screen.queryByRole('button',{name:'Create',exact:true})).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('HP for Geomantic Drake'),{target:{value:'50'}});
    view.unmount();
    render(<CombatRosterModule scope={{worldId:'elderwyld',encounterId:record().encounter_id,label:'Gate · prepared encounter'}}/>);
    await screen.findByRole('button',{name:'Recover local Combat draft'});
    await userEvent.click(screen.getByRole('button',{name:'Recover local Combat draft'}));
    expect(screen.getByLabelText('HP for Geomantic Drake')).toHaveValue('50');
    function combatSelectionKeyForTest(){return 'dmb-combat-selected-encounter:elderwyld';}
  });
  it('does not open a scoped encounter under a different selected World',async()=>{
    vi.spyOn(selectedWorld,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'other-world',name:'Other',documentId:null});
    const get=vi.spyOn(combatApi,'getAnyWorldCombatEncounter');const list=vi.spyOn(combatApi,'listWorldCombatEncounterPicker');
    render(<CombatRosterModule scope={{worldId:'elderwyld',encounterId:record().encounter_id,label:'Wrong World'}}/>);
    await waitFor(()=>expect(get).not.toHaveBeenCalled());expect(list).not.toHaveBeenCalled();
    expect(screen.queryByLabelText('HP for Geomantic Drake')).not.toBeInTheDocument();
  });

  it.each([[7,8],[16,13]])('applies the pinned Dexterity score %i to a d20 roll', (dexterity,total) => {
    const snapshot = {resource:{definition:{abilities:{dexterity}}}} as CombatMechanicsSnapshot;
    const [rolled] = rollEnemyInitiative([{...entity,mechanics_snapshot:snapshot}], () => 10);
    expect(rolled.init).toBe(total);
  });

  it('rolls active enemies separately, sorts and autosaves once without advancing', async () => {
    const others = [
      {...entity, team:'pc' as const}, {...entity, team:'ally' as const}, {...entity, team:'neutral' as const},
      {...entity, defeated:true}, {...entity, waiting_to_enter:true},
    ].map((row,i)=>({...row,id:'other'+i,name:'Other '+i,order:i+3}));
    const initial = record({draft:{...record().draft, entities:[
      entity, {...entity,id:'guard',name:'Guard',order:2,init:null}, ...others,
    ]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save = vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async (_w,_id,revision,draft)=>
      record({revision:revision+1,draft}));
    mount(undefined,true);
    await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByLabelText('Encounter'),initial.encounter_id);
    await userEvent.click(await screen.findByLabelText('Encounter options'));
    const roll = screen.getByRole('button',{name:'Roll enemy initiative'});
    const rng = vi.spyOn(Math,'random').mockReturnValueOnce(0).mockReturnValueOnce(.999);
    try { fireEvent.click(roll); } finally { rng.mockRestore(); }
    await screen.findByText('Saved · rev 2', {}, {timeout:2500});
    expect(save).toHaveBeenCalledTimes(1);
    const result = save.mock.calls[0][3];
    expect(result.entities.map(e=>[e.id,e.init])).toEqual([
      ['guard',20], ...others.map(e=>[e.id,14]), [entity.id,1],
    ]);
    expect(result).toMatchObject({active_turn_entity_id:entity.id,round_start_entity_id:entity.id,round:1});
  });

  it('unlocks only the selected Old Bath House turn and relocks on departure',async()=>{
    const saved=record();
    const cast=['Caelynn','Baergrom','Stafl','Hybrid'];
    Object.assign(saved.draft,{title:'Old Bath House',round:8,active_turn_entity_id:cast[0],
      round_start_entity_id:cast[0],entities:[...cast].reverse().map((id,i)=>({...entity,id,name:id,order:i+1})),
      effects:{cursor:10,processed:13,active:[],pending:[],recent:[],review_summons:[],
        history:{version:1,stream:'bath',intervals:[],decisions:[],ticks:cast.map((actor,i)=>({
          actor,id:'tick-'+i,kind:'turn.start',number:8}))}}});
    localStorage.setItem(combatSelectionKey(saved.world_id),saved.encounter_id);
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([saved]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(saved);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(
      async(_world,_id,revision,draft)=>({...saved,revision:revision+1,draft}));
    mount(undefined,true);
    const click=(name:string|RegExp)=>userEvent.click(screen.getByRole('button',{name}));
    const unlock=/Unlock this turn/;
    expect(await screen.findByRole('button',{name:unlock})).toHaveAttribute('aria-pressed','false');
    const round=()=>screen.getByText('Round').parentElement;
    expect(round()).toHaveTextContent('Caelynn → Baergrom');
    await click(unlock);
    expect(screen.getByRole('button',{name:'Lock this turn'})).toHaveAttribute('aria-pressed','true');
    expect(screen.queryByText('Undo effect')).toBeNull();
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(1),{timeout:2000});
    expect(save.mock.calls[0][3].effects?.retcon).toBe('tick-0');
    await click('Next turn');
    expect(round()).toHaveTextContent('Baergrom → Stafl');
    expect(screen.getByRole('button',{name:unlock})).toBeEnabled();
    await click('Back');
    expect(round()).toHaveTextContent('Caelynn → Baergrom');
    expect(screen.getByRole('button',{name:'Back'})).toBeDisabled();
    await click(unlock);
    await click('Lock this turn');
    for (let i=1;i<=3;i++) await click('Next turn');
    expect(round()).toHaveTextContent('Hybrid');
    expect(screen.queryByRole('button',{name:unlock})).toBeNull();
    await waitFor(()=>expect(save.mock.calls.at(-1)?.[3].effects).toEqual({...saved.draft.effects,cursor:13}),{timeout:2000});
  });

  it('keeps the round boundary on its pinned actor when initiative order changes',async()=>{
    const guard={...entity,id:'guard',name:'Watch guard',order:2,init:25};
    const initial=record({draft:{...record().draft,round:4,entities:[entity,guard]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await userEvent.click(screen.getByText("…", {selector: "summary"}));
    await userEvent.click(await screen.findByRole('button',{name:'Sort initiative'}));
    const round=()=>screen.getByText('Round').parentElement;
    await userEvent.click(screen.getByRole('button',{name:'Next turn'}));
    expect(screen.getByRole('row',{name:/Watch guard/})).toHaveClass('combat-roster-active-row');
    expect(round()).toHaveTextContent('4');
    await userEvent.click(screen.getByRole('button',{name:'Next turn'}));
    expect(round()).toHaveTextContent('5');
    await userEvent.click(screen.getByRole('button',{name:'Back'}));
    expect(round()).toHaveTextContent('4');
  });

  it('moves actors without initiative while preserving source, groups, staged inputs and round identity',async()=>{
    const resource=(await import('../../../../../tests/fixtures/statblocks/v1/exact-revision-response.json')).default;
    const snapshot={origin:'world_accepted_mechanics_v1',managed_world_id:'elderwyld',draft_id:'22222222-2222-4222-8222-222222222222',draft_version:3,
      acceptance_operation_id:'accept-one',acceptance_request_digest:'sha256:'+'a'.repeat(64),accepted_from_draft_version:1,accepted_from_candidate_id:null,
      locator:{provider:'dungeonmind',statblock_id:resource.statblock_id,revision_id:resource.revision_id,contract:resource.contract,contract_version:resource.contract_version,definition_digest:resource.definition_digest},resource,snapshot_digest:'sha256:'+'b'.repeat(64)} as CombatMechanicsSnapshot;
    const first={...entity,init:null,mechanics_snapshot:snapshot};
    const fallen={...entity,id:'fallen',name:'Fallen guard',order:2,defeated:true,hp:0};
    const guard={...entity,id:'guard',name:'Watch guard',order:3,init:null,hp:12,conditions:['Prone'],notes:'Retained guard note'};
    const initial=record({draft:{...record().draft,round:4,active_turn_entity_id:'guard',entities:[first,fallen,guard],
      groups:[{group_key:'patrol',label:'Patrol',statblock_path:null,member_ids:[first.id,guard.id],collapsed:false}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    expect(await screen.findByRole('button',{name:'Turn and HP for Watch guard'})).toHaveTextContent('/');
    expect(screen.getByLabelText('Name for Watch guard').closest('table')?.querySelector('.combat-turn-control, .combat-roster-quick-adjust')).toBeNull();
    expect(screen.getByLabelText('Notes for Watch guard')).toHaveAttribute('rows','1');
    const effects=screen.getByLabelText('Effects for Watch guard');
    expect(effects.closest('td')?.querySelector('input,textarea')).toBeNull();
    expect(screen.getByLabelText('Remove Prone from Watch guard')).toBeVisible();
    fireEvent.click(effects);
    expect(screen.getByLabelText('Condition name')).toHaveFocus();
    fireEvent.change(screen.getByLabelText('Condition name'),{target:{value:'Slowed'}});
    fireEvent.click(within(screen.getByRole('dialog')).getByText('Add'));
    expect(effects.closest('td')).toHaveTextContent('Slowed');
    fireEvent.click(screen.getByLabelText('Remove Slowed from Watch guard'));
    expect(screen.getByLabelText('Remove Prone from Watch guard')).toBeVisible();
    expect(screen.getByRole('button',{name:'Keep statblock open for Geomantic Drake'}).querySelector('svg')).toBeTruthy();
    expect(screen.queryByText('⋯')).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button',{name:'Turn and HP for Watch guard'}));
    const panel = screen.getByRole('dialog',{name:'Edit Watch guard'});
    expect(within(panel).getByLabelText('Damage for Watch guard')).toBeVisible();
    expect(within(panel).getByRole('button',{name:'Wait to enter'})).toBeEnabled();
    await userEvent.click(within(panel).getByRole('button',{name:'Done'}));
    const damage=await screen.findByLabelText('Damage for Geomantic Drake');fireEvent.change(damage,{target:{value:'7'}});
    await userEvent.click(screen.getByRole('button',{name:'Keep statblock open for Geomantic Drake'}));
    expect(await screen.findByRole('heading',{name:'Ironhide Brute'})).toBeInTheDocument();
    expect(screen.getByLabelText('Move Geomantic Drake earlier')).toBeDisabled();
    expect(screen.getByLabelText('Move Watch guard later')).toBeDisabled();
    expect(screen.getByLabelText('Move Fallen guard earlier')).toBeDisabled();
    expect(screen.getByLabelText('Move Fallen guard later')).toBeDisabled();
    const move=screen.getByRole('button',{name:'Move Geomantic Drake later'});move.focus();await userEvent.keyboard('{Enter}');
    expect(screen.queryByRole("dialog", {name: "Edit Geomantic Drake"})).not.toBeInTheDocument();
    expect(screen.getByLabelText('Damage for Geomantic Drake')).toBe(damage);expect(damage).toHaveValue(7);
    expect(screen.getByRole('complementary',{name:'Projected statblock for Geomantic Drake'})).toBeInTheDocument();
    expect(screen.getByRole('row',{name:/Watch guard/})).toHaveClass('combat-roster-active-row');
    expect(screen.getByText('Round').parentElement).toHaveTextContent('4');
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));await screen.findByText('Saved · rev 2');
    const moved=save.mock.calls[0][3];
    expect(moved.entities).toEqual([{...guard,order:1},fallen,{...first,order:3}]);
    expect(moved.groups).toEqual(initial.draft.groups);
    expect(moved).toMatchObject({active_turn_entity_id:'guard',round_start_entity_id:first.id,round:4});
    await userEvent.click(screen.getByRole('button',{name:'Move Geomantic Drake earlier'}));
    await userEvent.click(screen.getByText("…", {selector: "summary"}));
    await userEvent.click(screen.getByRole('button',{name:'Revert',exact:true}));
    expect(screen.getByLabelText('Move Geomantic Drake later')).toBeDisabled();
    await userEvent.click(screen.getByRole('button',{name:'Next turn'}));
    expect(screen.getByRole('row',{name:/Geomantic Drake/})).toHaveClass('combat-roster-active-row');
    expect(screen.getByText('Round').parentElement).toHaveTextContent('5');
  });

  it('requires explicit recovery for a manual move and saves the recovered order',async()=>{
    const guard={...entity,id:'guard',name:'Watch guard',order:2};
    const initial=record({draft:{...record().draft,entities:[entity,guard]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    const first=mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    await userEvent.click(screen.getByRole('button',{name:'Move Geomantic Drake later'}));first.unmount();
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const recover=await screen.findByRole('button',{name:'Recover local Combat draft'});
    expect(screen.getByLabelText('Move Geomantic Drake later')).toBeDisabled();
    await userEvent.click(recover);
    expect(screen.getByLabelText('Move Geomantic Drake later')).toBeDisabled();
    expect(screen.getByLabelText('Move Geomantic Drake earlier')).toBeEnabled();
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));await screen.findByText('Saved · rev 2');
    expect(save.mock.calls[0][3].entities.map(actor=>actor.id)).toEqual(['guard',entity.id]);
  });

  it('wraps on defeat, undoes the turn change and clears the last actor without treating zero HP as defeat',async()=>{
    const guard={...entity,id:'guard',name:'Watch guard',order:2,hp:0};
    const initial=record({draft:{...record().draft,active_turn_entity_id:'guard',entities:[entity,guard]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();
    await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>userEvent.click(screen.getByRole('button',{name}));
    await click('Open');
    await screen.findByRole('row',{name:/Watch guard/});
    const trigger=screen.getByRole('button',{name:'Defeated: Watch guard'});
    trigger.focus();
    await userEvent.keyboard('{Enter}');
    expect(screen.getByRole('button',{name:'Undo defeat of Watch guard'})).toHaveFocus();
    expect(screen.getByText('Round').parentElement).toHaveTextContent('2');
    await userEvent.keyboard('{Enter}');
    await waitFor(()=>expect(trigger).toHaveFocus());
    expect(screen.getByText('Round').parentElement).toHaveTextContent('1');
    expect(screen.getByRole('row',{name:/Watch guard/})).toHaveClass('combat-roster-active-row');
    await click('Turn and HP for Watch guard');
    await click('Wait to enter');
    expect(screen.getByText('Round').parentElement).toHaveTextContent('1');
    await click('Turn and HP for Watch guard');
    await click('Enter encounter');
    await click('Turn and HP for Watch guard');
    await click('Set Watch guard as current actor');
    await click('Done');
    await click('Defeated: Watch guard');
    screen.getByRole('button',{name:'Defeated: Geomantic Drake'}).focus();
    await userEvent.keyboard('{Enter}');
    expect(screen.getByRole('button',{name:'Undo defeat of Geomantic Drake'})).toHaveFocus();
    await click('Save');
    await waitFor(()=>expect(save).toHaveBeenCalled());
    expect(save.mock.calls.at(-1)![3]).toMatchObject({round:2,active_turn_entity_id:null});
  });

  it('retains defeated units and their notes, advances participation, and restores without healing',async()=>{
    const guard={...entity,id:'guard',name:'Watch guard',order:2,hp:12,max_hp:20};
    const initial=record({draft:{...record().draft,round:4,entities:[entity,guard]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    await userEvent.click(screen.getByRole('button',{name:'Open'}));
    const row=await screen.findByRole('row',{name:/Geomantic Drake/});
    const drakeDamage=screen.getByLabelText('Damage for Geomantic Drake');
    fireEvent.change(drakeDamage,{target:{value:'8'}});
    const guardDamage=screen.getByLabelText('Damage for Watch guard');
    fireEvent.change(guardDamage,{target:{value:'9'}});
    await userEvent.click(within(row).getByRole('button',{name:'Defeated: Geomantic Drake'}));
    expect(screen.getByLabelText('Damage for Watch guard')).toBe(guardDamage);
    expect(guardDamage).toHaveValue(9);
    expect(screen.getByRole('row',{name:/Watch guard/})).toHaveClass('combat-roster-active-row');
    expect(screen.getByText('Round').parentElement).toHaveTextContent('4');
    expect(screen.queryByRole('row',{name:/Geomantic Drake/})).toBeNull();
    await userEvent.click(screen.getByRole('button',{name:'Defeated (1)'}));
    const fallen=screen.getByRole('row',{name:/Geomantic Drake/});
    expect(screen.getByLabelText('Damage for Geomantic Drake')).toBe(drakeDamage);
    expect(drakeDamage).toHaveValue(8);
    expect(within(fallen).getByLabelText('Notes for Geomantic Drake')).toHaveValue('Guards the pass');
    expect(within(fallen).getByLabelText('HP for Geomantic Drake')).toHaveValue('76');
    await userEvent.click(within(fallen).getByRole('button',{name:'Restore Geomantic Drake'}));
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
    await waitFor(()=>expect(save).toHaveBeenCalledTimes(1));
    expect(save.mock.calls[0][3]).toMatchObject({round:4,active_turn_entity_id:'guard',entities:[entity,guard]});
  });

  it('recognizes a verified manual tracker Save only in its admitted Run scene',async()=>{
    vi.spyOn(selectedWorld,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'elderwyld',name:'Elderwyld',documentId:null});
    const initial=record();
    const run={schema_version:'dmb_world_play_run_record_v2',world_id:'elderwyld',run_id:'run',run_revision:4,playable_artifact_id:'plan',playable_revision:2,playable_work_revision_id:'work-2',playable_content_sha256:'c'.repeat(64)} as WorldPlayRunRecordV2;
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_world,_id,_revision,draft)=>({...initial,revision:2,draft}));
    render(<TourRunProvider run={run}><CombatRosterModule scope={{worldId:'elderwyld',encounterId:initial.encounter_id,label:'Run scene',initialRecord:initial,runScope:{runId:'run',sceneId:'scene'}}}/></TourRunProvider>);
    await screen.findByLabelText('HP for Geomantic Drake');
    expect(tourReadings.get('combat')?.observation).toBeUndefined();
    fireEvent.change(screen.getByLabelText('HP for Geomantic Drake'),{target:{value:'55'}});
    expect(tourReadings.get('combat')?.observation).toBeUndefined();
    await userEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
    await screen.findByText('Saved · rev 2');
    expect(save).toHaveBeenCalledTimes(1);
    expect(tourReadings.get('combat')?.observation).toMatchObject({origin:'acknowledged',target:{objectId:'run',revision:4},parent:{revisionId:'work-2'},proof:{kind:'combat-tracker',sceneId:'scene',encounterId:initial.encounter_id,baseRevision:1,savedRevision:2,actors:[{actorId:'drake-1',fields:['hp']}]}});
  });


  it('adds a batch under a controller, folds, detaches, reattaches and dismisses independently',async()=>{
    const initial=record();
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    const save=vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    const owner=await screen.findByLabelText('Name for Geomantic Drake');
    function add(){
      fireEvent.contextMenu(owner);
      fireEvent.click(screen.getByRole('menuitem',{name:'Add companion'}));
    }
    add();
    const modal=within(screen.getByRole('dialog'));
    for(const [name,value] of [['Companion name','Avatar'],['Quantity','2'],['HP','10']])
      fireEvent.change(modal.getByLabelText(name),{target:{value}});
    click('Add');
    fireEvent.change(screen.getByLabelText('HP for Avatar 1'),{target:{value:'4'}});
    expect(screen.getByLabelText('HP for Avatar 2')).toHaveValue('10');
    click('Companions of Geomantic Drake');
    expect(screen.getByLabelText('HP for Avatar 1')).not.toBeVisible();
    click('Companions of Geomantic Drake');
    click('Manage companion Avatar 1 of Geomantic Drake');
    click('Detach from Geomantic Drake');
    click('Save');
    await waitFor(()=>expect(save).toHaveBeenCalled());
    const rows=save.mock.calls.at(-1)![3].entities;
    expect(rows.find(row=>row.name==='Avatar 1')).not.toHaveProperty('companion');
    expect(rows.find(row=>row.name==='Avatar 2')?.companion?.controller_id).toBe(entity.id);
    await screen.findByRole('option',{name:'Mireward Gate · rev 2'});
    add();
    click('Attach existing');
    fireEvent.click(screen.getByRole('button',{name:/Avatar 1 · .*HP 4/}));
    click('Dismiss Avatar 2');
    expect(screen.queryByLabelText('HP for Avatar 2')).toBeNull();
    expect(screen.getByLabelText('HP for Avatar 1')).toHaveValue('4');
    click('Remove Geomantic Drake from encounter draft');
    expect(screen.getByLabelText('HP for Avatar 1')).toBeVisible();
    expect(screen.queryByLabelText('Dismiss Avatar 1')).toBeNull();
  });

  it('moves a controller block, sorts an independent sprite, reveals and resolves a follower turn',async()=>{
    const initial=record();
    const link={controller_id:entity.id,initiative:'after' as const};
    initial.draft.entities.push(
      {...entity,id:'fey',name:'Ogonob',order:2,init:2,companion:link},
      {...entity,id:'sprite',name:'Sprite',order:3,init:18,companion:{...link,initiative:'independent'}});
    initial.draft.effects={cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{
      id:'stun',name:'Stunned',source_id:'fey',target_ids:['fey'],owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:10,instructions:[{action:'save',timing:'start',whose:'target',
        instruction:'Resist',amount:'',dc:12,ends_on_success:true}],
    }]};
    const roll=vi.fn(()=>11);
    rollEnemyInitiative(initial.draft.entities,roll);
    expect(roll).toHaveBeenCalledTimes(2);
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');await screen.findByLabelText('HP for Ogonob');
    const order=()=>screen.getAllByLabelText(/^Name for /).map(row=>(row as HTMLInputElement).value);
    click('Move Geomantic Drake later');
    expect(order()).toEqual(['Sprite','Geomantic Drake','Ogonob']);
    click('Move Geomantic Drake earlier');
    expect(order()).toEqual(['Geomantic Drake','Ogonob','Sprite']);
    click('Sort initiative');
    expect(order()).toEqual(['Sprite','Geomantic Drake','Ogonob']);
    click('Companions of Geomantic Drake');
    expect(screen.getByLabelText('HP for Ogonob')).not.toBeVisible();
    expect(screen.getByLabelText('HP for Sprite')).toBeVisible();
    click('Next turn');
    expect(screen.getByLabelText('HP for Ogonob')).toBeVisible();
    expect(screen.getByLabelText('HP for Ogonob').closest('tr')).toHaveClass('combat-roster-active-row');
    click('Next turn');
    expect(screen.getByLabelText('This instruction')).toHaveValue('Resist');
    click('Success');
    expect(screen.getByLabelText('HP for Sprite').closest('tr')).toHaveClass('combat-roster-active-row');
    click('Defeated: Geomantic Drake');
    expect(screen.getByLabelText('HP for Ogonob')).toBeVisible();
    click('Next turn');
    expect(screen.getByLabelText('HP for Ogonob').closest('tr')).toHaveClass('combat-roster-active-row');
  });

  it('links a new ally to concentration and waits for explicit dismissal on review',async()=>{
    const initial=record();
    initial.draft.entities=[{...entity,team:'pc',name:'Ephanna'}];
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');await screen.findByLabelText('HP for Ephanna');
    click('Concentration for Ephanna');
    fireEvent.contextMenu(screen.getByLabelText('Name for Ephanna'));
    fireEvent.click(screen.getByRole('menuitem',{name:'Add companion'}));
    fireEvent.change(screen.getByLabelText('Companion name'),{target:{value:'Ogonob'}});
    fireEvent.click(screen.getByText('Summon duration'));
    await userEvent.selectOptions(screen.getByLabelText(/Review when/),'Concentration ends');
    click('Add');
    expect(screen.getByLabelText('Team for Ogonob')).toHaveValue('ally');
    click('Concentration for Ephanna');
    expect(screen.getByLabelText('HP for Ogonob')).toBeVisible();
    click('Review summons');
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button',{name:'Dismiss Ogonob'}));
    click('Close effects');
    expect(screen.queryByLabelText('HP for Ogonob')).toBeNull();
    expect(screen.getByLabelText('HP for Ephanna')).toBeVisible();
  });

  it('separates a self recipient from its cast and distinguishes overlapping sources',async()=>{
    const veil=(source_id:string,target_ids:string[])=>({
      id:'veil-'+source_id,name:'Spray',source_id,target_ids,owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],
      condition:{name:'Veil',action:'opaque',program:'a'.repeat(64),until:'end_caster_next_turn',source_turn_started:false} as const
    });
    const initial=record({draft:{...record().draft,active_turn_entity_id:entity.id,
      entities:[{...entity,name:'Mage'},{...entity,id:'other',order:2,name:'Scout'},{...entity,id:'ally',order:3,name:'Knight'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[veil(entity.id,[entity.id,'ally']),veil('other',['ally'])]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    const remove='End Veil for Mage · Mage';
    expect(await screen.findByRole('button',{name:'End Spray for all targets from Mage'})).toBeVisible();
    click(remove);
    expect(screen.queryByRole('button',{name:remove})).toBeNull();
    expect(screen.getByRole('button',{name:'End Veil for Knight · Mage'})).toBeVisible();
    click('End Veil for Knight · Scout');
    expect(screen.queryByRole('button',{name:'End Veil for Knight · Scout'})).toBeNull();
    expect(screen.getByRole('button',{name:'End Veil for Knight · Mage'})).toBeVisible();
  });

  it('shows terrain on the source and expires after its next turn',async()=>{
    const zone={id:'ground',name:'Storm',source_id:entity.id,target_ids:[],owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],
      terrain:{action:'opaque',program:'c'.repeat(64),terrain:'Difficult Terrain',substrate:'ground_in_cylinder',
        ends:'end_of_casters_next_turn',extra_foot_per_foot:1,source_turn_started:false} as const};
    const initial=record({draft:{...record().draft,active_turn_entity_id:entity.id,
      entities:[{...entity,name:'Mage'},{...entity,id:'other',order:2,name:'Scout'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[zone]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    fireEvent.click(await screen.findByText('Difficult Terrain'));
    expect(screen.getByText(/Ground in the cylinder costs 1 extra ft per foot until the end of Mage’s next turn/)).toBeVisible();
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}));
    click('Next turn');
    click('Next turn');
    expect(screen.getByText('Difficult Terrain')).toBeVisible();
    click('Next turn');
    expect(screen.queryByText('Difficult Terrain')).toBeNull();
  });

  it.each([true,false])('restores a critical later roll, manual settlement %s',async manual=>{
    const id='later:'+'a'.repeat(64);
    const armed={id,name:'Splash',source_id:entity.id,target_ids:['ally'],owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,end_queued_for:'ally',
      instructions:[{action:'reminder',timing:'end',whose:'target',dc:null,amount:'2d4',
        instruction:'Later',ends_on_success:false} as const],
      delayed:{id:'a'.repeat(64),cast:'x',source:entity.id,target:'ally',action:'opaque',slot:2,program:'b'.repeat(64),
        critical:true,count:2,sides:4,damage_type:'Acid',when:'end_target_next_turn',turn_started:true} as const};
    const initial=record({draft:{...record().draft,active_turn_entity_id:'ally',
      entities:[{...entity,name:'Mage'},{...entity,id:'ally',order:2,name:'Knight',hp:12,max_hp:15}],
      effects:{cursor:1,processed:1,recent:[],review_summons:[],active:[armed],pending:[{
        id:'due',actor_id:'ally',effect_id:id,instruction_index:0,damage:null,dc:null,amount:'2d4',instruction:'Later'}]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    fireEvent.click(await screen.findByText('1 due'));
    if(manual){
      fireEvent.click(screen.getByText('Resolve at table'));
      expect(screen.getByText(/critical hit doubles these dice/)).toBeVisible();
      click('Resolved at table');
    }else{
      const api=vi.spyOn(combatApi,'castDecision');
      for(const reply of [
        {status:'ask',request:'critical',decision:{kind:'later_critical_dice'}},
        {status:'ask',request:'dice',decision:{kind:'delayed_damage',count:4,sides:4}},
        {status:'proposal',ended:[],life:{hp:6,temporary:0,dead:false,incapacitated:false,prone:false}}
      ])api.mockResolvedValueOnce(reply as unknown as Awaited<ReturnType<typeof combatApi.castDecision>>);
      click('Roll damage →');
      fireEvent.click(await screen.findByText('Double dice'));
      fireEvent.change(await screen.findByLabelText(/Damage · 4d4/),{target:{value:'1 2 1 2'}});
      click('Apply damage');
      await waitFor(()=>expect(screen.queryByText('1 due')).toBeNull());
      expect(api.mock.calls.at(-1)?.[3]).toMatchObject({settle:'due',answers:[
        {request:'critical',value:true},{request:'dice',value:[1,2,1,2]},
      ]});
    }
    expect(screen.queryByText('1 due')).toBeNull();
    expect(screen.queryByText('Resolved at table')).toBeNull();
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}));
    expect(screen.getByLabelText('HP for Knight')).toHaveValue(manual?'12':'6');
  });

  it('shows the next attack on the recipient and lets the GM clear a manual roll',async()=>{
    const armed={id:'armed',name:'Signal',source_id:entity.id,target_ids:['ally'],owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],
      next_attack:{kind:'next_attack',action:'opaque',program:'a'.repeat(64),role:'defender',mode:'advantage',until:'end_of_casters_next_turn',turn_started:false} as const};
    const initial=record({draft:{...record().draft,active_turn_entity_id:entity.id,
      entities:[{...entity,name:'Mage'},{...entity,id:'other',order:2,name:'Scout'},{...entity,id:'ally',order:3,name:'Knight'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[armed]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    fireEvent.click(await screen.findByText(/Adv\. against/));
    expect(screen.getByText(/The next attack against Knight has advantage/)).toHaveTextContent(/end of Mage’s next turn/);
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}));
    click('End Adv. against for Knight · Mage');
    expect(screen.queryByText(/Adv\. against/)).toBeNull();
  });

  it('shows exact hit restrictions only on the recipient and explains each clock',async()=>{
    const ban=(id:string,operation:'regain_hp'|'opportunity_attack',expires:'source_next_end'|'target_next_start')=>({
      id,name:'Spell '+id,source_id:entity.id,target_ids:['ally'],owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],
      prevention:{kind:'prevent',action:id,program:'a'.repeat(64),operation,expires,source_turn_started:false} as const
    });
    const initial=record({draft:{...record().draft,active_turn_entity_id:entity.id,
      entities:[{...entity,name:'Mage'},{...entity,id:'other',order:2,name:'Scout'},{...entity,id:'ally',order:3,name:'Knight'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[ban('hp','regain_hp','source_next_end'),ban('oa','opportunity_attack','target_next_start')]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    fireEvent.click(await screen.findByText(/No HP recovery/));
    expect(screen.getByText(/Cannot regain HP until the end of Mage’s next turn/)).toBeVisible();
    expect(screen.getByText(/start of Knight’s next turn. Other reactions are unaffected/)).toBeVisible();
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}));
    click('Next turn');
    click('Next turn');
    expect(screen.queryByText(/No opportunity attacks/)).toBeNull();
    click('Next turn');
    fireEvent.click(await screen.findByText(/No HP recovery/));
    expect(screen.getByText(/Cannot regain HP until the end of Mage’s current turn/)).toBeVisible();
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}));
  });

  it.each(['speed','sense'])('names the recipients of separate %s casts on source removal controls',async(kind)=>{
    const speed={id:'quick',name:'Stride',source_id:entity.id,target_ids:['other','ally'],
      owner_id:null,summon_ids:[],concentration:false,notes:'',rounds_left:null,instructions:[],
      ...(kind==='sense'?{sense:{action:'opaque',feet:150,program:'b'.repeat(64),remaining_cycles:600,awaiting_source:false}}:{speed:{kind:'increase_speed',action:'opaque',feet:10,include_special:true,expires:'elapsed',
        remaining_cycles:600,awaiting_source:false} as const})};
    const initial=record({draft:{...record().draft,active_turn_entity_id:entity.id,
      entities:[{...entity,name:'Mage'},{...entity,id:'other',order:2,name:'Scout'},{...entity,id:'ally',order:3,name:'Knight'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{...speed,target_ids:['other']},{...speed,id:'another',target_ids:['ally']}]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    await screen.findByRole('button',{name:'End Stride from Mage for Scout'});
    click('End Stride from Mage for Scout');
    expect(screen.getByRole('button',{name:'End Stride from Mage for Knight'})).toBeVisible();
    expect(screen.getAllByText(kind==='sense'?'◇ Stride · 150 ft':'◇ Speed +10 ft')).toHaveLength(1);
  });

  it('distinguishes the source from recipients on a restored elapsed increase',async()=>{
    const speed={id:'quick',name:'Stride',source_id:entity.id,target_ids:['other','ally'],
      owner_id:null,summon_ids:[],concentration:false,notes:'',rounds_left:null,instructions:[],
      speed:{kind:'increase_speed',action:'opaque',feet:10,include_special:true,expires:'elapsed',
        remaining_cycles:600,awaiting_source:false} as const};
    const initial=record({draft:{...record().draft,active_turn_entity_id:entity.id,
      entities:[{...entity,name:'Mage'},{...entity,id:'other',order:2,name:'Scout'},{...entity,id:'ally',order:3,name:'Knight'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[speed]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    const chips=await screen.findAllByText('◇ Speed +10 ft');
    expect(chips).toHaveLength(2);
    fireEvent.click(chips[0]);
    expect(screen.getByText(/Speed and special speeds .*600 rounds remaining at Mage/)).toBeVisible();
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}));
    click('End Stride for Scout · Mage');
    expect(screen.getAllByText('◇ Speed +10 ft')).toHaveLength(1);
    click('End Stride from Mage for Knight');
    expect(screen.queryByText('◇ Speed +10 ft')).toBeNull();
  });

  it('shows the strongest speed chip and reveals the remaining source after expiry',async()=>{
    const slow=(source_id:string,feet:number)=>({
      id:'slow-'+source_id,name:'Frost',source_id,target_ids:['ally'],owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],
      speed:{kind:'reduce_speed',action:'opaque',feet,include_special:true,expires:'source_next_start'} as const
    });
    const initial=record({draft:{...record().draft,active_turn_entity_id:entity.id,
      entities:[{...entity,name:'Mage'},{...entity,id:'other',order:2,name:'Scout'},{...entity,id:'ally',order:3,name:'Knight'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[slow(entity.id,10),slow('other',15)]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    fireEvent.click(await screen.findByText('◇ Speed −15 ft'));
    expect(screen.getByText(/Speed and special speeds −15 ft until the start of Scout’s next turn/)).toBeVisible();
    fireEvent(screen.getByRole('dialog'),new Event('cancel',{cancelable:true}));
    click('Next turn');
    expect(await screen.findByText('◇ Speed −10 ft')).toBeVisible();
    expect(screen.queryByText('◇ Speed −15 ft')).toBeNull();
  });

  it('removes one recipient or ends the entire effect from the caster row',async()=>{
    const initial=record({draft:{...record().draft,entities:[{...entity,name:'Mage'},{...entity,id:'ally',name:'Knight'}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{
        id:'fog',name:'Fog',source_id:entity.id,target_ids:[entity.id,'ally'],owner_id:null,summon_ids:['ally'],
        concentration:false,notes:'',rounds_left:2,instructions:[],
      }]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    const end=await screen.findByLabelText('End Fog for Knight');
    expect(screen.getByLabelText('End Fog for all targets from Mage')).toBeVisible();
    fireEvent.click(end);
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.queryByLabelText('End Fog for Knight')).toBeNull();
    expect(screen.getByLabelText('End Fog for Mage')).toBeVisible();
    click('Undo effect');
    expect(screen.getAllByText('◇ Fog')).toHaveLength(2);
    click('End Fog for all targets from Mage');
    expect(screen.queryAllByText('◇ Fog')).toHaveLength(0);
  });

  it('chains departure checks and stops on arrival with a new start check',async()=>{
    const initial=record({draft:{...record().draft,entities:[entity],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{
        id:'stun',name:'Stunned',source_id:entity.id,target_ids:[entity.id],owner_id:null,summon_ids:[],
        concentration:false,notes:'',rounds_left:10,instructions:[{action:'save',timing:'end',whose:'target',
          instruction:'Resist',amount:'',dc:12,ends_on_success:true},
          {action:'reminder',timing:'round',whose:'round',instruction:'Close',amount:'',dc:null,ends_on_success:false},
          {action:'reminder',timing:'start',whose:'target',instruction:'Arrive',amount:'',dc:null,ends_on_success:false}],
      }]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    const next=await screen.findByRole('button',{name:'Next turn'});

    fireEvent.click(next);
    click('Failure');
    expect(screen.getByLabelText('This instruction')).toHaveValue('Close');
    fireEvent.click(screen.getByText('Skip'));
    click('Skip this check');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(next).toHaveAttribute('data-turn-due','1');
    fireEvent.click(next);
    expect(screen.getByLabelText('This instruction')).toHaveValue('Arrive');
    click('Done');
    expect(screen.getByLabelText('This instruction')).toHaveValue('Resist');
    click('Success');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(next).not.toHaveAttribute('data-turn-due');
  });

  it('holds Next turn for the current save even after dismissal, and only advances once resolved',async()=>{
    const initial=record({draft:{...record().draft,entities:[entity,{...entity,id:'guard',order:2,name:'Guard',conditions:['Prone']}],
      effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{
        id:'stun',name:'Stunned',source_id:entity.id,target_ids:[entity.id],owner_id:null,summon_ids:[],
        concentration:false,notes:'',rounds_left:10,instructions:[{action:'save',timing:'end',whose:'target',
          instruction:'Resist',amount:'',dc:12,ends_on_success:true}],
      }]}}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    const next=await screen.findByRole('button',{name:'Next turn'});
    const row=screen.getByRole('row',{name:/Geomantic Drake/});
    fireEvent.click(next);
    expect(screen.getByText('Resolve before advancing')).toBeVisible();
    click('Close effects');
    expect(next).toBeEnabled();
    expect(next).toHaveAttribute('data-turn-due','1');
    expect(screen.getByRole('button',{name:'Back'})).toBeDisabled();
    expect(row).toHaveClass('combat-roster-active-row');
    click('Defeated: Geomantic Drake');
    expect(screen.getByText('Resolve before advancing')).toBeVisible();
    click('Close effects');
    expect(row).toHaveClass('combat-roster-active-row');
    fireEvent.click(next);
    expect(screen.getByRole('dialog',{name:'Resolve before advancing'})).toBeVisible();
    click('Failure');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(next).not.toHaveAttribute('data-turn-due');
    expect(screen.getByRole('button',{name:'Back'})).toBeEnabled();
    expect(row).not.toHaveClass('combat-roster-active-row');
    expect(screen.queryByText('1 due')).toBeNull();
    fireEvent.click(next);
    expect(row).toHaveClass('combat-roster-active-row');
    fireEvent.click(next);
    click('Success');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.queryByText('◇ Stunned')).toBeNull();
    expect(row).not.toHaveClass('combat-roster-active-row');
    expect(next).toBeEnabled();
  });

  it('retains the original condition on invalid or cancelled recurring setup',async()=>{
    const initial=record({draft:{...record().draft,entities:[{...entity,name:'Mage',conditions:['Burning','Prone']}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    await screen.findByLabelText('Effects for Mage');
    const launcher=screen.getByLabelText('Effects for Mage');
    const configure=()=>{
      click('Burning');
      fireEvent.click(screen.getByText('Effect options'));
      click('+ Recurring step');
      fireEvent.change(screen.getByLabelText('Amount or dice'),{target:{value:'1d6'}});
    };
    const save=()=>fireEvent.click(within(screen.getByRole('dialog')).getByText('Save'));
    configure();
    fireEvent.click(screen.getByLabelText('Remove Mage from targets'));
    save();
    expect(screen.getByRole('alert')).toHaveTextContent('Add targets');
    expect(launcher).toHaveAttribute('aria-description','Burning, Prone');
    click('Close effects');
    configure();
    expect(screen.getByLabelText('Remove Mage from targets')).toBeVisible();
    save();
    expect(launcher).toHaveAttribute('aria-description','Prone');
    expect(screen.getByText('◇ Burning')).toBeVisible();
    fireEvent.click(launcher);
    expect(screen.getByLabelText('Condition name')).toHaveValue('');
    expect(screen.queryByText('End Burning')).toBeNull();
    click('Close effects');
  });

  it('ends simple effects directly from the panel or pill and supports undo',async()=>{
    const initial=record({draft:{...record().draft,entities:[{...entity,name:'Mage',hp:19,temp_hp:0}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    await screen.findByLabelText('Effects for Mage');
    fireEvent.click(screen.getByLabelText('Effects for Mage'));
    fireEvent.change(screen.getByLabelText('Condition name'),{target:{value:'Bardic Inspiration'}});
    expect(screen.getByText('Effect options').closest('details')).not.toHaveAttribute('open');
    await userEvent.type(screen.getByLabelText('Condition name'),'{Enter}');
    expect(screen.getByLabelText('Remove Bardic Inspiration from Mage')).toBeVisible();
    click('Bardic Inspiration');
    expect(screen.getByLabelText('Condition name')).toHaveValue('Bardic Inspiration');
    fireEvent.change(screen.getByLabelText('Condition name'),{target:{value:'Inspiration'}});
    fireEvent.click(within(screen.getByRole('dialog')).getByText('Save'));
    click('Inspiration');
    fireEvent.change(screen.getByLabelText('Condition name'),{target:{value:'Bardic Inspiration'}});
    fireEvent.click(screen.getByText('Effect options'));
    fireEvent.change(screen.getByLabelText('Rounds'),{target:{value:'2'}});
    fireEvent.click(within(screen.getByRole('dialog')).getByText('Save'));
    expect(screen.queryByLabelText('Remove Inspiration from Mage')).toBeNull();
    click('Bardic Inspiration');
    click('End Bardic Inspiration');
    expect(screen.queryByText('Confirm end')).toBeNull();
    click('Close effects');
    expect(screen.queryByLabelText('End Bardic Inspiration for Mage')).toBeNull();
    click('Undo effect');
    click('End Bardic Inspiration for Mage');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.queryByLabelText('End Bardic Inspiration for Mage')).toBeNull();
  });

  it('shows linked consequences and ends a parent and its dependent in one click',async()=>{
    const initial=record({draft:{...record().draft,entities:[{...entity,name:'Mage',hp:19,temp_hp:0}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    await screen.findByLabelText('Effects for Mage');
    fireEvent.click(screen.getByLabelText('Effects for Mage'));
    fireEvent.change(screen.getByLabelText('Condition name'),{target:{value:'Bardic Inspiration'}});
    fireEvent.click(screen.getByText('Effect options'));
    fireEvent.change(screen.getByLabelText('Rounds'),{target:{value:'2'}});
    click('Add');
    fireEvent.click(screen.getByLabelText('Effects for Mage'));
    fireEvent.click(screen.getByText('Effect options'));
    fireEvent.change(screen.getByLabelText('Condition name'),{target:{value:'Encore'}});
    fireEvent.click(screen.getByText('Notes, owner & summons'));
    await userEvent.selectOptions(screen.getByLabelText('Owner'),'Ends with Bardic Inspiration · Mage');
    click('Add');
    click('End Encore for Mage');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.queryByLabelText('End Encore for Mage')).toBeNull();
    expect(screen.getByLabelText('End Bardic Inspiration for Mage')).toBeVisible();
    click('Undo effect');
    click('End Bardic Inspiration for Mage');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.queryByLabelText('End Bardic Inspiration for Mage')).toBeNull();
    expect(screen.queryByLabelText('End Encore for Mage')).toBeNull();
    click('Undo effect');
    expect(screen.getByLabelText('End Encore for Mage')).toBeVisible();
    click('◇ Bardic Inspiration');
    expect(screen.getByText('Ends Bardic Inspiration, Encore.')).toBeVisible();
    click('End Bardic Inspiration');
    expect(screen.queryByText('Confirm end')).toBeNull();
    expect(screen.queryByText('End Encore')).toBeNull();
    expect(screen.queryByText('End Bardic Inspiration')).toBeNull();
    click('Close effects');
  });

  it('checks concentration on damage and restores the pending check on undo',async()=>{
    const initial=record({draft:{...record().draft,entities:[{...entity,name:'Mage',hp:19,temp_hp:0}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Encounter'}),initial.encounter_id);
    const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}));
    click('Open');
    const toggle=await screen.findByRole('button',{name:'Concentration for Mage'});
    expect(screen.getByLabelText('Defeated: Mage').nextElementSibling).toBe(toggle);
    expect(toggle.querySelector('.combat-brain')).toBeTruthy();
    expect(toggle.textContent).toBe('');
    expect(toggle).toHaveAttribute('aria-pressed','false');
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed','true');
    expect(screen.queryByRole('dialog',{name:'Ongoing effects'})).toBeNull();
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed','false');
    fireEvent.click(screen.getByLabelText('Effects for Mage'));
    fireEvent.change(screen.getByLabelText('Condition name'),{target:{value:'Cloud'}});
    fireEvent.click(screen.getByText('Effect options'));
    fireEvent.click(screen.getByLabelText('Concentration'));
    click('Add');
    click('Turn and HP for Mage');
    fireEvent.change(screen.getByLabelText('Damage for Mage'),{target:{value:'7'}});
    click('Damage');
    click('Done');
    expect(toggle).toHaveTextContent('!');
    click('1 due');
    click('Failure');
    click('Close effects');
    expect(toggle).toHaveAttribute('aria-pressed','false');
    click('Undo effect');
    expect(toggle).toHaveAttribute('aria-pressed','true');
    click('1 due');
    expect(screen.getByText('7 damage')).toBeTruthy();
    expect(screen.getByLabelText('HP for Mage')).toHaveValue('12');
    click('Success');
    expect(screen.getByText('End Cloud')).toBeTruthy();
    click('Close effects');
    fireEvent.change(screen.getByLabelText('HP for Mage'),{target:{value:'-3'}});
    fireEvent.change(screen.getByLabelText('Temp HP for Mage'),{target:{value:'8'}});
    click('Turn and HP for Mage');
    click('Damage');
    click('Done');
    expect(screen.getByLabelText('HP for Mage')).toHaveValue('-3');
    expect(screen.getByLabelText('Temp HP for Mage')).toHaveValue(1);
    click('1 due');
    click('Success');
    click('Close effects');
    click('Turn and HP for Mage');
    click('Done');
    fireEvent.change(screen.getByLabelText('HP for Mage'),{target:{value:'-1000000'}});
    click('Turn and HP for Mage');
    click('Damage');
    expect(screen.getByText(/Damage requires whole HP/)).toBeTruthy();
    expect(screen.queryByText('1 due')).toBeNull();
    click('Set Mage as current actor');
    click('Wait to enter');
    expect(screen.queryByText('Undo effect')).toBeNull();
    expect(screen.queryByText('1 due')).toBeNull();
  });

  it('preserves plain conditions on invalid input and frees a slot after removal',async()=>{
    const conditions=Array.from({length:31},(_,i)=>'Mark '+i);
    const initial=record({draft:{...record().draft,entities:[{...entity,conditions}]}});
    vi.spyOn(combatApi,'listWorldCombatEncounterPicker').mockResolvedValue([initial]);
    vi.spyOn(combatApi,'getAnyWorldCombatEncounter').mockResolvedValue(initial);
    vi.spyOn(combatApi,'saveWorldCombatEncounter').mockImplementation(async(_w,_i,revision,draft)=>({...initial,revision:revision+1,draft}));
    mount();await screen.findByRole('option',{name:'Mireward Gate · rev 1'});
    await userEvent.selectOptions(screen.getByLabelText('Encounter'),initial.encounter_id);
    fireEvent.click(screen.getByRole('button',{name:'Open'}));
    const button=await screen.findByLabelText('Effects for Geomantic Drake');
    fireEvent.click(button);

    function add(value:string) {
      fireEvent.change(screen.getByLabelText('Condition name'),{target:{value}});
      fireEvent.click(within(screen.getByRole('dialog')).getByText('Add'));
    }
    for(const invalid of ['  ',' Mark 1 ']){
      add(invalid);
      expect(screen.getByRole('alert')).toBeVisible();
      expect(button).toHaveAttribute('aria-description',conditions.join(', '));
    }
    add(' Prone ');
    fireEvent.click(button);
    add('Slowed');
    expect(screen.getByRole('alert')).toBeVisible();
    expect(button).toHaveAttribute('aria-description',[...conditions,'Prone'].join(', '));
    fireEvent.click(screen.getByLabelText('Close effects'));
    fireEvent.click(screen.getByLabelText('Remove Prone from Geomantic Drake'));
    fireEvent.click(button);
    add('Slowed');
    expect(button).toHaveAttribute('aria-description',[...conditions,'Slowed'].join(', '));
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});
