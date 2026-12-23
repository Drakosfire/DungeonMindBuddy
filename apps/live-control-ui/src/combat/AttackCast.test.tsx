import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {CombatPlayerSheet} from '../players/CombatPlayerSheet';
import {fromFields} from '../players/importSheet';
import {playerActor} from '../players/CombatPlayers';
import * as api from '../players/api';
import type {CombatEncounterDraft} from './combatTypes';
import type {Casting} from './AttackCast';
afterEach(()=>{cleanup();sessionStorage.clear();vi.restoreAllMocks();});
it.each([['Eldritch Blast','267',2],['Fire Bolt','274',1]] as const)('resumes %s without spending a slot',async(name,page,count)=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const record:api.Snapshot={pc_id:'pc',revision:2,operation_id:crypto.randomUUID(),created_at:'',
    digest:'a'.repeat(64),sheet:fromFields([{CharacterName:'Pilot','CLASS  LEVEL':'Warlock 6'}])};
  const actor=playerActor(record,'w');
  const draft:CombatEncounterDraft={schema:'dmb_combat_encounter_draft_v1',title:'Session',round:2,
    active_turn_entity_id:actor.id,round_start_entity_id:actor.id,queue_model:'circular_barrel_v1',
    groups:[],provenance:[],entities:[actor,{...actor,id:'b',name:'Target',ac:15}]};
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  vi.spyOn(api,'companion').mockResolvedValue(null);
  vi.spyOn(api,'readCharacter').mockResolvedValue({reading:{interpretation:{version:'a'.repeat(64),review:'accepted'},evidence:{spans:[
    {page:1,id:'occ',text:name,locator:{field:'spellName1'}},
    {page:1,id:'ref',text:'PHB-2024 '+page,locator:{field:'spellPage1'}},
    {page:1,id:'grant',text:'Class',locator:{field:'spellSource1'}}]}}} as api.SavedReading);
  const send=vi.fn(async (x:any)=>x.answers.length?{status:'saved'}:{status:'ask',request:'q',bonus:7,damage_type:'Fire',decision:x.targets.length?
    {kind:'attack',target:'b',count:1,index:0,bonus:7,dc:15,dice:{}}:{kind:'targets',count,eligible:['b']}});
  const casting={key:'world-revision',send} as Casting;
  const close=vi.fn();
  const open=()=>render(<CombatPlayerSheet casting={casting} world="test" pin={actor.player_sheet!} actor={actor} draft={draft} close={close}/>);
  open();
  fireEvent.click(await screen.findByRole('button',{name}));
  fireEvent.click(screen.getByText(/Cast · SRD/));
  for(let i=0;i<count;i++)fireEvent.click(await screen.findByLabelText('Target Target'));
  fireEvent.click(screen.getByText(/Roll attacks/));
  await screen.findByLabelText('d20');
  cleanup();
  open();
  fireEvent.click(await screen.findByRole('button',{name}));
  fireEvent.click(screen.getByText(/Resume/));
  fireEvent.change(await screen.findByLabelText('d20'),{target:{value:'12'}});
  fireEvent.click(screen.getByText('Resolve →'));
  await waitFor(()=>expect(close).toHaveBeenCalledOnce());
  expect(send.mock.lastCall?.[0]).toMatchObject({occurrence:'occ',targets:Array(count).fill('b'),answers:[{request:'q',value:{d20:[12],dice:{}}}]});
});
