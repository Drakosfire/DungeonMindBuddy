import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {CombatPlayerSheet} from '../players/CombatPlayerSheet';
import {fromFields} from '../players/importSheet';
import {playerActor} from '../players/CombatPlayers';
import * as api from '../players/api';
import {type Offer,summon,finishSummons} from './summon';
import type {CombatEncounterDraft} from './combatTypes';
import {isCombatRecoveryDraft} from './validateCombatRecovery';
import {stepCombatTurn} from './combatTurn';
import {effectBoundary} from './effectTiming';
import {endEffect} from './effectResolution';

afterEach(()=>{cleanup();vi.restoreAllMocks();});
const record:api.Snapshot={pc_id:'pc',revision:2,operation_id:crypto.randomUUID(),created_at:'',
  digest:'a'.repeat(64),sheet:fromFields([{CharacterName:'Pilot','CLASS  LEVEL':'Pilot 5'}])};
const actor=playerActor(record,'w');
const draft:CombatEncounterDraft={schema:'dmb_combat_encounter_draft_v1',title:'Session',round:2,
  active_turn_entity_id:actor.id,round_start_entity_id:actor.id,queue_model:'circular_barrel_v1',
  groups:[],provenance:[],entities:[actor]};
const offer:Offer={occurrence:'entry',title:'Summon Fey',kind:'Fey Spirit',source:'Manual',definition:'b'.repeat(64),
  version:'c'.repeat(64),export:'d'.repeat(64),choice:'Mood',variants:[{label:'Fuming',text:'Advantage'}],
  lines:[{label:'Blade',text:'Force'}],hp:30,ac:15,rounds:600,concentration:true,
  duration:'1 hour',guidance:'Action',initiative:'after',end_at_hp:0};
const cast={name:'Companion',offer,option:0};

it('keeps one selected card across recovery and tracks a real turn and expiry',()=>{
  const next=summon(draft,actor,cast);
  const saved=JSON.parse(JSON.stringify(next)) as CombatEncounterDraft;
  expect(isCombatRecoveryDraft(saved)).toBe(true);
  const child=saved.entities[1];
  expect(isCombatRecoveryDraft({...saved,entities:[saved.entities[0],{...child,player_sheet:actor.player_sheet}]})).toBe(false);
  expect(child.companion_card?.lines.at(-1)?.label).toBe('Fuming');
  expect(saved.active_turn_entity_id).toBe(actor.id);
  const turn=effectBoundary(saved,stepCombatTurn(saved,'next'));
  expect(turn.active_turn_entity_id).toBe(child.id);
  expect(effectBoundary(turn,stepCombatTurn(turn,'next')).effects?.active[0].rounds_left).toBe(599);
  const ended=endEffect(saved,saved.effects!.active[0].id);
  expect(ended.effects?.review_summons).toEqual([child.id]);
  child.hp=0;
  expect(finishSummons(saved).effects?.active).toHaveLength(0);
  expect(finishSummons(saved).effects?.review_summons).toEqual([child.id]);
});

it('requires explicit replacement and retains the earlier row for GM review',()=>{
  const next=summon(draft,actor,cast);
  expect(()=>summon(next,next.entities[0],cast)).toThrow(/concentration/);
  const replaced=summon(next,next.entities[0],{...cast,replace:next.effects!.active[0].id});
  expect(replaced.effects?.active).toHaveLength(1);
  expect(replaced.effects?.review_summons).toEqual([next.entities[1].id]);
});

it('opens the pinned PC, cancels without writing, and revalidates before adding once',async()=>{
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  mockReading();
  const read=vi.spyOn(api,'companion').mockResolvedValue(offer);
  const commit=vi.fn(()=>true);
  render(<CombatPlayerSheet world="test" pin={actor.player_sheet!} actor={actor} draft={draft} commit={commit} close={()=>{}}/>);
  fireEvent.click(await screen.findByRole('button',{name:'Summon Fey'}));
  expect(screen.queryByText('Summon')).toBeNull();
  fireEvent.click(await screen.findByRole('button',{name:'Cast Summon Fey'}));
  fireEvent.click(screen.getByText('Cancel'));
  expect(commit).not.toHaveBeenCalled();
  expect(screen.getByRole('button',{name:'Cast Summon Fey'})).toHaveFocus();
  fireEvent.click(screen.getByRole('button',{name:'Cast Summon Fey'}));
  fireEvent.change(screen.getByLabelText('Name'),{target:{value:'Moss'}});
  fireEvent.click(screen.getByText('Fuming'));
  read.mockResolvedValueOnce(null);
  fireEvent.click(screen.getByText('Summon'));
  await screen.findByRole('alert');
  expect(commit).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Summon'));
  await waitFor(()=>expect(commit).toHaveBeenCalledTimes(1));
  expect(commit).toHaveBeenCalledWith(draft,expect.objectContaining({entities:[expect.anything(),expect.objectContaining({name:'Moss'})]}));
  expect(read.mock.calls.at(-1)?.[4]).toBe(offer.version);
});

it('invalidates a pending summon when the encounter is being replaced',async()=>{
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  mockReading();
  let release!:(value:Offer)=>void;
  const deferred=new Promise<Offer>(resolve=>{release=resolve;});
  const read=vi.spyOn(api,'companion').mockResolvedValueOnce(offer).mockReturnValueOnce(deferred);
  const commit=vi.fn(()=>true);
  const props={world:'test',pin:actor.player_sheet!,actor,draft,close:()=>{}};
  const view=render(<CombatPlayerSheet {...props} commit={commit}/>);
  fireEvent.click(await screen.findByRole('button',{name:'Cast Summon Fey'}));
  fireEvent.click(screen.getByText('Fuming'));
  fireEvent.click(screen.getByText('Summon'));
  expect(read).toHaveBeenCalledTimes(2);
  view.rerender(<CombatPlayerSheet {...props}/>);
  release(offer);
  await screen.findByText(/Combat changed/);
  expect(commit).not.toHaveBeenCalled();
});

function mockReading(version=offer.version){
  vi.spyOn(api,'readCharacter').mockResolvedValue({reading:{
    interpretation:{version,review:'accepted'},
    evidence:{spans:[
      {page:1,id:'entry',text:'Summon Fey',locator:{field:'spellName1'}},
      {page:1,id:'source',text:'PHB-2024 326',locator:{field:'spellPage1'}},
      {page:1,id:'hex',text:'Hex',locator:{field:'spellName2'}}
    ]}
  }} as api.SavedReading);
}

it('keeps a mismatched binding inspectable without casting controls',async()=>{
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  mockReading('other');
  vi.spyOn(api,'companion').mockResolvedValue(offer);
  render(<CombatPlayerSheet world="test" pin={actor.player_sheet!} actor={actor} draft={draft} commit={()=>true} close={()=>{}}/>);
  fireEvent.click(await screen.findByRole('button',{name:'Summon Fey'}));
  expect(screen.queryByText('Summon')).toBeNull();
  expect(await screen.findByText(/PHB 2024 · p. 326/)).toBeTruthy();
});

import {occurrences} from '../players/Spells';
it('preserves repeated grants, separates pages and flags conflicting citations',()=>{
  const rows=occurrences(['spellName1','spellSource1','spellName1','spellPage1','spellPage1'].map((field,i)=>({
    locator:{field},id:String(i),page:i<2?1:2,text:['Mist','Gift','Mist','A','B'][i]
  })));
  expect(rows).toMatchObject([{context:'Gift',source:'',ambiguous:false},{context:'',source:'A / B',ambiguous:true}]);
});

it('never offers the action on another occurrence or on Hex',async()=>{
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  mockReading();
  vi.spyOn(api,'companion').mockResolvedValue({...offer,occurrence:'different'});
  render(<CombatPlayerSheet world="test" pin={actor.player_sheet!} actor={actor} draft={draft} commit={()=>true} close={()=>{}}/>);
  fireEvent.click(await screen.findByRole('button',{name:'Summon Fey'}));
  fireEvent.click(screen.getByRole('button',{name:'Hex'}));
  expect(await screen.findByText(/^Rules .*Multiple editions/)).toBeTruthy();
  expect(screen.queryByText('Summon')).toBeNull();
});

import {applyPool,type SaveCard} from './stagedSave';
import {damageCheck,resolvePrompt} from './effectResolution';
import {prepareTurn} from './effectTiming';
const staged:SaveCard={name:'Sleep',occurrence:'sleep',version:offer.version,sequence:0,remaining:null,
  pool:{id:'pact',label:'Pact Magic',capacity:2,level:3,refresh:'Short or long rest'},
  rounds:10,dc:15,save:'Wisdom',concentration:true,initial:'Incapacitated',final:'Unconscious',
  ends_on_damage:true,repeat:'target.end',guidance:'Check immunity',description:'Choose creatures.'};
const foe={...actor,id:'foe',order:2,name:'Creature',player_sheet:null};
const scene={...draft,entities:[actor,foe]};
function decide(d:CombatEncounterDraft,result:'failure'|'success'){
  return resolvePrompt(d,d.effects!.pending[0].id,{result});
}
function advance(d:CombatEncounterDraft){
  return effectBoundary(d,stepCombatTurn(d,'next'));
}
it('spends once for many targets, resolves separate saves and wakes only the damaged target',()=>{
  const cast=applyPool(scene,actor,staged,'cast',2,['foe',actor.id]);
  expect(cast.pools?.[0].remaining).toBe(1);
  expect(cast.effects?.pending).toHaveLength(2);
  expect(isCombatRecoveryDraft(JSON.parse(JSON.stringify(cast)))).toBe(true);
  const malformed=structuredClone(cast);
  malformed.effects!.active[1].owner_id=null;
  expect(isCombatRecoveryDraft(malformed)).toBe(false);
  expect(isCombatRecoveryDraft({...cast,pools:[...cast.pools!,...cast.pools!]})).toBe(false);
  expect(prepareTurn(cast,stepCombatTurn(cast,'next'))).toBe(cast);
  const failed=decide(decide(cast,'failure'),'failure');
  expect(failed.effects?.active.map(e=>e.name)).toEqual(['Sleep','Incapacitated','Incapacitated']);
  const next=advance(failed);
  expect(next.effects?.pending).toHaveLength(0);
  const held=prepareTurn(next,stepCombatTurn(next,'next'))!;
  expect(held.effects?.pending.map(p=>p.actor_id)).toEqual(['foe']);
  const asleep=decide(held,'failure');
  expect(asleep.effects?.active[1].name).toBe('Unconscious');
  const awake=damageCheck(asleep,'foe',1);
  expect(awake.effects?.active.map(e=>e.name)).toEqual(['Sleep','Incapacitated']);
  const back=advance(awake);
  const repeat=prepareTurn(back,stepCombatTurn(back,'next'))!;
  expect(repeat.effects?.pending[0].actor_id).toBe(actor.id);
  expect(decide(repeat,'success').effects?.active).toHaveLength(0);
  expect(awake.pools).toEqual(cast.pools);
});
it('handles automatic success, concentration replacement, lost focus, waking and expiry',()=>{
  const initial=applyPool(scene,actor,staged,'cast',1,['foe']);
  expect(decide(initial,'success').effects?.active).toHaveLength(0);
  expect(()=>applyPool(scene,actor,staged,'cast',0,['foe'])).toThrow();
  const failed=decide(initial,'failure');
  expect(()=>applyPool(failed,actor,staged,'cast',2,['foe'])).toThrow(/concentration/);
  expect(decide(damageCheck(failed,actor.id,8),'failure').effects?.active).toHaveLength(0);
  expect(endEffect(failed,failed.effects!.active[1].id).effects?.active).toHaveLength(0);
  const asleep=decide(advance(advance(failed)),'failure');
  expect(asleep.effects?.active[1].name).toBe('Unconscious');
  let current=asleep;
  for(let i=0;i<18;i++)current=advance(current);
  expect(current.effects?.active).toHaveLength(0);
  expect(current.effects?.pending).toHaveLength(0);
  expect(current.pools?.[0].remaining).toBe(0);
});
it('casts from the accepted occurrence only after selecting targets and a starting count',async()=>{
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  vi.spyOn(api,'companion').mockResolvedValue(null);
  vi.spyOn(api,'stagedOffer').mockResolvedValue(staged);
  vi.spyOn(api,'readCharacter').mockResolvedValue({reading:{interpretation:{version:offer.version,review:'accepted'},
    evidence:{spans:[{page:1,id:'sleep',text:'Sleep',locator:{field:'spellName1'}}]}}} as api.SavedReading);
  const spend=vi.fn(async()=>{}),close=vi.fn();
  render(<CombatPlayerSheet world="test" pin={actor.player_sheet!} actor={actor} draft={scene} spend={spend} close={close}/>);
  fireEvent.click(await screen.findByRole('button',{name:'Cast Sleep'}));
  const submit=await screen.findByRole('button',{name:/Cast · Level 3/});
  expect(submit).toBeDisabled();
  fireEvent.click(screen.getByLabelText('Creature'));
  expect(screen.queryByRole('combobox')).toBeNull();
  fireEvent.click(screen.getByLabelText('Slot 2'));
  expect(submit).toBeEnabled();
  fireEvent.click(screen.getByLabelText('Slot 2'));
  expect(submit).toBeDisabled();
  expect(screen.getByRole('button',{name:'Save count'})).toBeEnabled();
  fireEvent.click(screen.getByLabelText('Slot 1'));
  fireEvent.click(screen.getByLabelText('Slot 2'));
  fireEvent.click(submit);
  await waitFor(()=>expect(close).toHaveBeenCalledTimes(1));
  expect(spend).toHaveBeenCalledWith(scene,expect.objectContaining({pools:[expect.objectContaining({remaining:1})]}),true);
});

import {useEffectControls} from './useEffectControls';

it('distinguishes the caster’s whole cast from their own target pill',()=>{
  const cast=applyPool(scene,actor,staged,'cast',2,['foe',actor.id]);
  function Row(){
    return useEffectControls(cast,false,()=>true).row(actor.id);
  }
  render(<Row/>);
  expect(screen.getByText('◇ Sleep (cast)')).toBeTruthy();
  expect(screen.getByLabelText('End Sleep for all targets from '+actor.name)).toBeTruthy();
  expect(screen.getByLabelText('End Sleep for '+actor.name)).toBeTruthy();
});

it("shows a pending turn's sheet without querying old offers and loads spell actions on focus",async()=>{
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  mockReading();
  const read=vi.spyOn(api,'companion').mockResolvedValue(offer);
  vi.stubGlobal("IntersectionObserver",class {observe(){} disconnect(){}});
  try{
    const sheet=(turnPending:boolean)=><CombatPlayerSheet world="test" pin={actor.player_sheet!}
      actor={actor} draft={draft} close={()=>{}} turnPending={turnPending} commit={()=>true}/>;
    const page=render(sheet(true));
    await screen.findByText('Waiting for the turn to save…');
    expect(api.readCharacter).not.toHaveBeenCalled();
    page.rerender(sheet(false));
    const spell=await screen.findByRole('button',{name:'Summon Fey'});
    expect(read).not.toHaveBeenCalled();
    fireEvent.focus(spell);
    await waitFor(()=>expect(read).toHaveBeenCalledTimes(1));
    fireEvent.click(spell);
    expect(await screen.findByRole('button',{name:'Cast Summon Fey'})).toBeVisible();
  }finally{vi.unstubAllGlobals()}
});

it("identifies the incoming actor immediately and preserves sheet commands and focus through the roster read",async()=>{
  let release!:(catalog:api.Catalog)=>void;
  vi.spyOn(api,"roster").mockReturnValue(new Promise(resolve=>{release=resolve}));
  mockReading();
  vi.spyOn(api,"companion").mockResolvedValue(null);
  render(<CombatPlayerSheet world="test" pin={actor.player_sheet!} actor={actor} draft={draft}
    commands={<button>Close sheet</button>} close={()=>{}}/>);
  const close=screen.getByRole("button",{name:"Close sheet"});
  close.focus();
  expect(screen.getByRole("heading",{name:actor.name})).toBeVisible();
  expect(api.readCharacter).not.toHaveBeenCalled();
  expect(screen.queryByText("Ability scores")).toBeNull();
  release({sheets:[record],native_world_id:"w"} as api.Catalog);
  await screen.findByText("Ability scores");
  expect(screen.getByRole("button",{name:"Close sheet"})).toBe(close);
  expect(close).toHaveFocus();
});

it("keeps a printed spell open and focused while the turn and its offers catch up",async()=>{
  const printed={...record,sheet:{...record.sheet,spellcasting:"Summon Fey\nHex"}};
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[printed],native_world_id:'w'} as api.Catalog);
  mockReading();
  const read=vi.spyOn(api,'companion').mockResolvedValue(offer);
  const sheet=(turnPending:boolean)=><CombatPlayerSheet world="test" pin={actor.player_sheet!}
    actor={actor} draft={draft} close={()=>{}} turnPending={turnPending} commit={()=>true}/>;
  const page=render(sheet(true));
  const spell=await screen.findByRole('button',{name:'Summon Fey'});
  spell.focus();
  fireEvent.click(spell);
  expect(spell).toHaveAttribute("aria-expanded","true");
  expect(api.readCharacter).not.toHaveBeenCalled();
  expect(read).not.toHaveBeenCalled();
  expect(screen.queryByRole("button",{name:"Cast Summon Fey"})).toBeNull();
  page.rerender(sheet(false));
  await screen.findByRole("button",{name:"Cast Summon Fey"});
  expect(screen.getByRole("button",{name:"Summon Fey"})).toBe(spell);
  expect(spell).toHaveFocus();
  expect(spell).toHaveAttribute("aria-expanded","true");
  const cast=screen.getByRole("button",{name:"Cast Summon Fey"});
  fireEvent.click(cast);
  expect(cast).toHaveAttribute("aria-expanded","true");
  page.rerender(sheet(true));
  expect(screen.queryByRole("button",{name:"Cast Summon Fey"})).toBeNull();
  page.rerender(sheet(false));
  expect(await screen.findByRole("button",{name:"Cast Summon Fey"})).toHaveAttribute("aria-expanded","false");
  expect(spell).toHaveAttribute("aria-expanded","true");
});

it.each([false,true])("Magic waits for a reading and distinguishes capacity from spells (empty=%s)",async empty=>{
  const {Spells}=await import("../players/Spells");
  const caster={...record,sheet:{...record.sheet,level:5},progression:{total:5,bonus:3,
    capacity:{shared:{owners:["wizard"],rank:5,counts:[4,3,2]},independent:{}}}};
  const {StandardActions}=await import("../players/StandardActions");
  const {CharacterReader}=await import("../players/CharacterReader");
  mockReading();
  const read=vi.mocked(api.readCharacter);
  const resolved=read.getMockImplementation()!;
  let release!:()=>void;
  read.mockImplementationOnce((...args)=>new Promise<void>(resolve=>release=resolve).then(()=>resolved(...args)));
  const menu={status:"standard" as const,roots:["Magic"],forms:{cast:{label:"Magic",root:"Magic",operation:null,skills:[],hold:null}},
    grants:[],movement:{speed:30,extra:0,used:0}};
  render(<div className="combat-player">
    <StandardActions actor={actor} draft={draft} casting={{key:"a",send:vi.fn()}} prepared={menu}/>
    <CharacterReader record={record} world="test" catalog={{native_world_id:"w"} as api.Catalog}
      combatSpells={reading=><>
        <Spells record={caster} combat raw={reading&&!empty?"Quiet Mist":""}/>
        {reading&&<span>Saved spells</span>}
      </>}/>
  </div>);
  fireEvent.click(screen.getByText(/Standard actions/));
  fireEvent.click(await screen.findByRole("button",{name:"Magic"}));
  expect(screen.getByText("SRD slot capacity")).toBeVisible();
  expect(screen.getByText("Loading spells and features…")).toHaveFocus();
  release();
  await screen.findByText("Saved spells");
  expect(screen.queryByRole("alert")).toBeNull();
  const summary=screen.getByText("Spells",{selector:"summary"});
  summary.parentElement!.scrollIntoView=vi.fn();
  fireEvent.click(screen.getByRole("button",{name:"Magic"}));
  if(empty)expect(screen.getByRole("alert")).toHaveTextContent("No spells recorded on this sheet.");
  else expect(summary).toHaveFocus();
});
