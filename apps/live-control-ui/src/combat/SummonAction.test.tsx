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
const offer:Offer={title:'Summon Fey',kind:'Fey Spirit',source:'Manual',definition:'b'.repeat(64),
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
  const read=vi.spyOn(api,'companion').mockResolvedValue(offer);
  const commit=vi.fn(()=>true);
  render(<CombatPlayerSheet world="test" pin={actor.player_sheet!} actor={actor} draft={draft} commit={commit} close={()=>{}}/>);
  fireEvent.click(await screen.findByText('Summon Fey'));
  fireEvent.click(screen.getByText('Cancel'));
  expect(commit).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Summon Fey'));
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
  let release!:(value:Offer)=>void;
  const deferred=new Promise<Offer>(resolve=>{release=resolve;});
  const read=vi.spyOn(api,'companion').mockResolvedValueOnce(offer).mockReturnValueOnce(deferred);
  const commit=vi.fn(()=>true);
  const props={world:'test',pin:actor.player_sheet!,actor,draft,close:()=>{}};
  const view=render(<CombatPlayerSheet {...props} commit={commit}/>);
  fireEvent.click(await screen.findByText('Summon Fey'));
  fireEvent.click(screen.getByText('Fuming'));
  fireEvent.click(screen.getByText('Summon'));
  expect(read).toHaveBeenCalledTimes(2);
  view.rerender(<CombatPlayerSheet {...props}/>);
  release(offer);
  await screen.findByText(/Combat changed/);
  expect(commit).not.toHaveBeenCalled();
});
