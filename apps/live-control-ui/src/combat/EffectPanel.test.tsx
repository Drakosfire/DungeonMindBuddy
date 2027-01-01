import userEvent from '@testing-library/user-event';
import {useState} from 'react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {manualCombatRecord,sideCombatRecord} from './ManualCombat.testSupport';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {effectBoundary} from './effectTiming';
import {EffectPanel} from './EffectPanel';

beforeEach(()=>{
  HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.open=true;});
  HTMLDialogElement.prototype.close=vi.fn();
});
afterEach(cleanup);

function TestPanel(){
  const [draft,set]=useState<AnyCombatDraft>(()=>manualCombatRecord().draft);
  return <EffectPanel draft={draft} source={draft.entities[0].id}
    close={()=>{}} commit={next=>{set(next);return true;}}/>;
}
const click=(text:string)=>fireEvent.click(screen.getByText(text));
const fill=(label:string,value:string)=>fireEvent.change(screen.getByLabelText(label),{target:{value}});

it('tracks damage, adjudicates a check and ends concentration',()=>{
  render(<TestPanel/>);
  fill('Effect name','Fog');
  click('Concentration');
  click('Start effect');
  fill('Damage taken','8');
  click('Queue check only');
  fill('DC','10000');
  click('Save this occurrence');
  expect(screen.getByRole('alert').textContent).toContain('DC');
  fill('DC','14');
  click('Save this occurrence');
  expect(screen.queryByText('Save this occurrence')).toBeNull();
  click('Failure');
  expect(screen.queryByText('End Fog')).toBeNull();
  expect(screen.getByText(/failure 14/)).toBeTruthy();
});

it('requires targets and distinguishes round steps from turns',()=>{
  render(<TestPanel/>);
  fill('Effect name','Scorch');
  click('+ Recurring step');
  fireEvent.click(screen.getByLabelText('Remove Crew from targets'));
  fill('Trigger','round');
  fill('Amount or dice','2d6');
  click('Start effect');
  expect(screen.getByRole('alert').textContent).toContain('affected');
  click('+ Add targets');
  fireEvent.click(screen.getByLabelText('Crew'));
  click('Start effect');
  expect(screen.getByText(/Round close · damage 2d6/)).toBeTruthy();
  click('End Scorch');
  expect(screen.queryByText('Confirm end')).toBeNull();
  expect(screen.queryByText('End Scorch')).toBeNull();
});

it('distinguishes creatures with the same name by roster position',()=>{
  const {draft}=manualCombatRecord();
  draft.entities.push({...draft.entities[0],id:'second'});
  render(<EffectPanel draft={draft} source="second" close={()=>{}} commit={()=>true}/>);
  expect(screen.queryByLabelText('Crew · #1')).toBeNull();
  click('+ Add targets');
  fill('Search targets','#2');
  expect(screen.queryByLabelText('Crew · #1')).toBeNull();
  fireEvent.click(screen.getByLabelText('Crew · #2'));
  fill('Search targets','missing');
  expect(screen.getByText('No matching combatants')).toBeTruthy();
  click('Done with targets');
  fireEvent.click(screen.getByLabelText('Remove Crew · #2 from targets'));
  click('+ Add targets');
  expect(screen.getByLabelText('Crew · #2')).not.toBeChecked();
});

it('keeps search separate from Enter to start concentration without targets',async()=>{
  const user=userEvent.setup();
  render(<TestPanel/>);
  expect(screen.queryByLabelText('Crew')).toBeNull();
  await user.type(screen.getByLabelText('Effect name'),'Ward');
  click('Concentration');
  click('+ Add targets');
  await user.type(screen.getByLabelText('Search targets'),'cre{Enter}');
  expect(screen.getByLabelText('Crew')).toBeTruthy();
  click('Done with targets');
  await user.click(screen.getByLabelText('Effect name'));
  await user.keyboard('{Enter}');
  expect(screen.getByText('End Ward')).toBeTruthy();
});

it('keeps targets and summons distinct after filtering and closing the pickers',()=>{
  const {draft}=sideCombatRecord();
  const commit=vi.fn(()=>true);
  render(<EffectPanel draft={draft} source={draft.entities[0].id} close={()=>{}} commit={commit}/>);
  fill('Effect name','Ward');
  click('+ Add targets');
  fireEvent.click(screen.getByLabelText('Crew'));
  fill('Search targets','watch');
  click('Done with targets');
  click('Notes, owner & summons');
  click('+ Add summons');
  fireEvent.click(screen.getByLabelText('Watcher'));
  fill('Search summons','crew');
  click('Done with summons');
  click('Notes, owner & summons');
  click('Start effect');
  expect(commit).toHaveBeenCalledWith(expect.objectContaining({
    effects:expect.objectContaining({active:[expect.objectContaining({
      target_ids:[draft.entities[0].id],summon_ids:[draft.entities[1].id],
    })]}),
  }));
});

it('defaults a ten-round Stunned save to the row and queues it at the end of that turn',()=>{
  const {draft}=sideCombatRecord();
  const [recipient,other]=draft.entities;
  const commit=vi.fn((_next:AnyCombatDraft)=>true);
  render(<EffectPanel draft={draft} source={recipient.id} close={()=>{}} commit={commit}/>);
  fill('Effect name','Stunned');
  fill('Rounds','10');
  click('+ Recurring step');
  fill('Action','save');
  fill('When','end');
  expect((screen.getByLabelText('Success ends for this entity') as HTMLInputElement).checked).toBe(true);
  click('Start effect');
  const saved=commit.mock.calls[0][0];
  expect(saved.effects?.active[0]).toMatchObject({target_ids:[recipient.id],rounds_left:10,
    instructions:[expect.objectContaining({whose:'target',timing:'end',ends_on_success:'recipient'})]});
  const before={...draft,effects:saved.effects,turn:{...draft.turn,active_actor_id:recipient.id}};
  const after={...before,turn:{...draft.turn,active_actor_id:other.id}};
  expect(effectBoundary(before,after).effects?.pending.map(p=>p.actor_id)).toEqual([recipient.id]);
  expect(effectBoundary(after,before).effects?.pending).toHaveLength(0);
});

it('drops the implicit recipient with the last step and respects a different explicit recipient',()=>{
  const {draft}=sideCombatRecord();
  const commit=vi.fn((_next:AnyCombatDraft)=>true);
  render(<EffectPanel draft={draft} source={draft.entities[0].id} close={()=>{}} commit={commit}/>);
  fill('Effect name','Burning');
  click('+ Recurring step');
  click('Remove step');
  expect(screen.queryByLabelText('Remove Crew from targets')).toBeNull();
  click('+ Add targets');
  fireEvent.click(screen.getByLabelText('Watcher'));
  click('Done with targets');
  click('+ Recurring step');
  fill('Amount or dice','1d6');
  click('Start effect');
  expect(commit.mock.calls[0][0].effects?.active[0].target_ids).toEqual([draft.entities[1].id]);
});

it('previews a save and applies a separate source without moving the recipient',()=>{
  const {draft}=sideCombatRecord();
  const [recipient,other]=draft.entities;
  const commit=vi.fn((_next:AnyCombatDraft)=>true);
  render(<EffectPanel draft={draft} source={recipient.id} close={()=>{}} commit={commit}/>);
  fill('Effect name','Grappled');
  click('+ Recurring step');
  fill('Action','save');
  fill('Effect source',other.id);
  expect(screen.getByText(/First save · Start of next matching turn/)).toBeTruthy();
  click('Also check immediately');
  expect(commit).not.toHaveBeenCalled();
  click('Start effect');
  const state=commit.mock.calls[0][0].effects!;
  expect(state.active[0]).toMatchObject({source_id:other.id,target_ids:[recipient.id]});
  expect(state.pending[0].actor_id).toBe(recipient.id);
});

it('previews only the remaining round closes for a backdated duration',()=>{
  const {draft}=sideCombatRecord();
  const actor=draft.entities[0].id;
  const current={...draft,turn:{...draft.turn,active_actor_id:actor}};
  let timed=effectBoundary(draft,current);
  for(let i=0;i<3;i++)timed=effectBoundary(timed,timed,'round');
  render(<EffectPanel draft={timed} source={actor} close={()=>{}} commit={()=>true}/>);
  fill('Rounds','4');
  click('Began now');
  fill('Began',timed.effects!.history!.ticks.find(t=>t.kind==='turn.start')!.id);
  expect(screen.getByText(/Expires after 1 round close,/)).toBeTruthy();
  fill('Rounds','3');
  expect(screen.queryByText(/Expires after/)).toBeNull();
  expect(screen.getByText(/Already expired/)).toBeTruthy();
});

import {SavedEffectHistory} from './SavedEffectHistory';
import * as combatApi from './combatApi';
it('reads saved World edges on demand, retries and excludes the escape tick', async()=>{
  const record=sideCombatRecord();
  const ticks=['begin','stop'].map(id=>({id,number:1,actor:'a',kind:'turn.start' as const}));
  record.draft.effects={active:[],pending:[],review_summons:[],recent:[],cursor:0,processed:0,
    history:{stream:'run',version:1,ticks,decisions:[],intervals:[
      {effect:'g',source:'a',targets:['b'],name:'Grappled',applied:0,began:0,ended:1}]}};
  const read=vi.spyOn(combatApi,'savedEffectProjection').mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue({world_id:record.world_id,encounter_id:record.encounter_id,revision:record.revision,
      visibility:'dungeonbuddy.visibility:gm',local:0,edges:[{id:'g',source_label:'Hybrid',target_label:'Caelynn',
        name:'Grappled',temporal_scope:{payload:{kind:'interval',stream_id:'run',
          start:{tick_id:'begin',position:1},stop:{tick_id:'stop',position:2}}}}]});
  render(<SavedEffectHistory record={record}/>);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText(/World history/));
  fireEvent.click(await screen.findByText('Retry'));
  expect(await screen.findByText(/Hybrid → Caelynn/)).toBeTruthy();
  fill('Show effects at','2');
  expect(screen.queryByText(/Hybrid → Caelynn/)).toBeNull();
  read.mockRestore();
});

it('lets the GM explicitly end the whole effect on a successful save',()=>{
  const {draft}=sideCombatRecord();
  const commit=vi.fn((_next:AnyCombatDraft)=>true);
  render(<EffectPanel draft={draft} source={draft.entities[0].id} close={()=>{}} commit={commit}/>);
  fill('Effect name','Binding');
  click('+ Recurring step');
  fill('Action','save');
  fireEvent.click(screen.getByText('Save options'));
  fireEvent.click(screen.getByLabelText('End for everyone on success'));
  click('Start effect');
  expect(commit.mock.calls[0][0].effects?.active[0].instructions[0].ends_on_success).toBe(true);
});

it("shows the recipient's current equipment in the pending save dialog",async()=>{
  const {ArmorProvider}=await import("./DerivedArmor");
  const api=await import("./combatApi");
  const draft={schema:"dmb_combat_encounter_draft_v1",entities:[{id:"a",name:"Scout",ac:13}],
    mechanical_changes:[{subject:"a",source:"equipment.observation",result:{observation:"set"}}],
    effects:{active:[{id:"hold",source_id:"b",target_ids:["a"],name:"Hold",instructions:[{action:"save"}],
      roll_grant:{retry:{condition:"Held",ability:"Wisdom",dc:16,bonuses:{a:2}}}}],
      pending:[{id:"save",actor_id:"a",effect_id:"hold",instruction_index:0}]}
  } as unknown as import("./combatTypes").CombatEncounterDraft;
  const read=vi.spyOn(api,"castDecision").mockResolvedValue({status:"armor",projections:{},equipment:{a:{saving_throw:1}}} as never);
  try{
    render(<ArmorProvider draft={draft} world="test" id="enc" revision={3} dirty={false}>
      <EffectPanel draft={draft} turn advancing source={null} settle={vi.fn()} commit={()=>true} close={vi.fn()}/>
    </ArmorProvider>);
    expect(await screen.findByText(/Equipment adds \+1/)).toBeVisible();
    expect(screen.getByLabelText("Save bonus")).toHaveValue(2);
  }finally{read.mockRestore()}
});
