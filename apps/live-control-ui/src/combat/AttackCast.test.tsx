import {CombatRosterWorkspace} from './CombatRosterWorkspace';
import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {CombatPlayerSheet} from '../players/CombatPlayerSheet';
import {fromFields} from '../players/importSheet';
import {playerActor} from '../players/CombatPlayers';
import * as api from '../players/api';
import type {CombatEncounterDraft} from './combatTypes';
import type {Casting} from './AttackCast';
afterEach(()=>{cleanup();sessionStorage.clear();vi.restoreAllMocks();});
it.each([['Ray of Frost','311',1,'Sorcerer','Sorcerer'],['Ray of Frost','311',1,'Wizard','Wizard'],['Acid Splash','239',4,'Wizard','Wizard',true],['Acid Splash','239',4,'Wizard','Wizard',false],['Eldritch Blast','267',2,'Warlock','Warlock'],['Fire Bolt','274',1,'Warlock','Eldritch Invocations'],['Poison Spray','306',1,'Wizard','Wizard'],['Poison Spray','306',1,'Warlock','Warlock']] as const)('resumes %s without spending a slot',async(name,page,count,cls,grant,one=false)=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const record:api.Snapshot={pc_id:'pc',revision:2,operation_id:crypto.randomUUID(),created_at:'',
    digest:'a'.repeat(64),sheet:fromFields([{CharacterName:'Pilot','CLASS  LEVEL':cls+' 6'}])};
  const actor=playerActor(record,'w');
  const draft:CombatEncounterDraft={schema:'dmb_combat_encounter_draft_v1',title:'Session',round:2,
    active_turn_entity_id:actor.id,round_start_entity_id:actor.id,queue_model:'circular_barrel_v1',
    groups:[],provenance:[],entities:[actor,{...actor,id:'b',name:'Target',ac:15},{...actor,id:'c',name:'Other',ac:13}]};
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  vi.spyOn(api,'companion').mockResolvedValue(null);
  vi.spyOn(api,'readCharacter').mockResolvedValue({reading:{interpretation:{version:'a'.repeat(64),review:'accepted'},evidence:{spans:[
    {page:1,id:'occ',text:name,locator:{field:'spellName1'}},
    {page:1,id:'ref',text:'PHB-2024 '+page,locator:{field:'spellPage1'}},
    {page:1,id:'ability',text:cls==='Wizard'?'INT':'CHA',locator:{field:'spellCastingAbility0'}},
    {page:1,id:'caster',text:cls,locator:{field:'spellCastingClass0'}},
    {page:1,id:'grant',text:grant,locator:{field:'spellSource1'}}]}}} as api.SavedReading);
  const send=vi.fn(async (x:any)=>count===4&&x.targets.length?
    x.answers.length===x.targets.length+1?{status:'saved'}:{status:'ask',request:'area'+x.answers.length,decision:x.answers.length?
      {kind:'save',ability:'dexterity',target:x.targets[x.answers.length-1],count:1,bonus:0,dc:15,dice:{}}:
      {kind:'damage',area:true,shared:x.targets.length>1,count:2,sides:6,target:x.targets[0]}}:
    x.answers.length?{status:'saved'}:{status:'ask',request:'q',bonus:7,damage_type:'Fire',decision:x.targets.length?
    {kind:'attack',target:'b',count:1,index:0,bonus:7,dc:15,dice:{}}:{kind:'targets',count,...(name==='Ray of Frost'?{on_hit:{feet:10},range:'60 feet',components:'V, S'}:{}),area:count===4,ability:'dexterity',eligible:['b','c']}});
  const casting={key:'world-revision',send,offers:async()=>[{occurrence:'occ',name,paid:false}]} as Casting;
  const close=vi.fn();
  const mount=()=>render(<CombatRosterWorkspace playerWorld="test" casting={casting} draft={draft} renderRow={(e,p)=>
    <tr key={e.id}><td><button onClick={ev=>p.open(ev.currentTarget)}>Sheet {e.name}</button></td></tr>}/>);
  mount();
  fireEvent.click(screen.getByText('Sheet Pilot'));
  if(cls==='Wizard')fireEvent.click(await screen.findByLabelText('Open as modal'));
  fireEvent.click(await screen.findByRole('button',{name:'Cast '+name}));
  const target=await screen.findByLabelText('Target Target');
  expect(screen.getByLabelText('Target Pilot')).toBeDisabled();
  fireEvent.click(target.closest('tr')!);
  expect(target).toHaveAttribute('aria-pressed','true');
  if(count===4){
    fireEvent.click(target);
    expect(target).toHaveAttribute('aria-pressed','false');
    fireEvent.click(target);
    const recipients=one?['Target']:['Target','Other'];
    if(!one)fireEvent.click(screen.getByLabelText('Target Other'));
    const button=screen.getByText(one?/Roll damage/:/Roll shared damage/);
    expect(button).toBeDisabled();
    for(const name of recipients)fireEvent.change(screen.getByLabelText(name+' save bonus'),{target:{value:'0'}});
    fireEvent.click(button);
    await screen.findByText(one?'Damage · Target':'Shared damage · 2 creatures');
    for(const die of await screen.findAllByLabelText('d6'))fireEvent.change(die,{target:{value:'5'}});
    fireEvent.click(screen.getByText(/Resolve →/));
    for(const who of recipients){
      await screen.findByText('dexterity save · '+who);
      fireEvent.change(screen.getByLabelText('d20'),{target:{value:'11'}});
      fireEvent.click(screen.getByText(/Resolve →/));
    }
    await waitFor(()=>expect(send.mock.lastCall?.[0].answers).toHaveLength(recipients.length+1));
    expect(send.mock.lastCall?.[0].targets).toEqual(one?['b']:['b','c']);
    return;
  }
  if(count>1){
    fireEvent.click(target);
    expect(target).toHaveTextContent('×2');
    fireEvent.click(screen.getByLabelText('Remove attack from Target'));
    expect(target).toHaveTextContent('×1');
  }
  fireEvent.keyDown(cls==='Wizard'?screen.getByLabelText('Cancel cast'):target,{key:'Escape'});
  expect(screen.queryByLabelText('Target Target')).toBeNull();
  expect(send).toHaveBeenCalledTimes(1);
  fireEvent.click(await screen.findByRole('button',{name:'Cast '+name}));
  fireEvent.click(await screen.findByLabelText('Target Target'));
  fireEvent.click(screen.getByLabelText('Target Other'));
  if(name==='Ray of Frost'){
    expect(screen.getByText(/Speed and special speeds −10 ft/)).toBeTruthy();
    expect(screen.getByText(/60 feet/)).toBeTruthy();
  }
  fireEvent.click(screen.getByText(/Roll attacks/));
  await screen.findByLabelText('d20');
  expect(send.mock.lastCall?.[0].targets).toEqual(count===1?['c']:['b','c']);
  expect(Object.keys(send.mock.lastCall?.[0].rulings)).toEqual(count===1?['c']:['b','c']);
  fireEvent.click(screen.getByLabelText('Cancel cast'));
  cleanup();
  const open=()=>render(<CombatPlayerSheet casting={casting} world="test" pin={actor.player_sheet!} actor={actor} draft={draft} close={close}/>);
  open();
  fireEvent.click(await screen.findByRole('button',{name:'Cast '+name}));
  expect(screen.getByRole('button',{name})).toHaveAttribute('aria-expanded','false');
  for(let i=0;i<count;i++)fireEvent.click(await screen.findByLabelText('Target Target'));
  fireEvent.click(screen.getByText(/Roll attacks/));
  await screen.findByLabelText('d20');
  cleanup();
  open();
  fireEvent.click(await screen.findByRole('button',{name:'Resume '+name}));
  fireEvent.change(await screen.findByLabelText('d20'),{target:{value:'12'}});
  fireEvent.click(screen.getByText('Resolve →'));
  await waitFor(()=>expect(close).toHaveBeenCalledOnce());
  expect(send.mock.lastCall?.[0]).toMatchObject({occurrence:'occ',targets:Array(count).fill('b'),answers:[{request:'q',value:{d20:[12],dice:{}}}]});
});

import {AttackCast} from './AttackCast';
const balances=[{level:2,capacity:3,remaining:2,sequence:5},{level:3,capacity:2,remaining:1,sequence:8}];
function paidFixture(options:number[],pools:import("./SlotChoice").Pool[]=balances,save=false,extra={},label="Inflict Wounds",group=false,free=false){
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const actor=playerActor({pc_id:'test',revision:1,operation_id:crypto.randomUUID(),created_at:'',
    digest:'a'.repeat(64),sheet:fromFields([{CharacterName:'Wizard'}])},'native');
  const send=vi.fn(async (x:any)=>x.adjust?{status:'saved'}:free||x.slot?
    {status:'ask',request:'two',pools:free?undefined:pools,decision:{kind:'targets',count:save?(label==="Inflict Wounds"?1:4):x.slot+1,eligible:group?[actor.id,'ally']:[actor.id],area:save,ability:'constitution',dc:14,range:'Touch',components:'V, S',...extra},bonus:7,damage_type:'Fire'}:
    options.length?{status:'ask',request:'one',pools,decision:{kind:'slot',options}}:{status:'hold',reason:'slots',pools});
  const casting={key:"paid",send,inspect:send} as unknown as Casting;
  render(<AttackCast inspecting paid={!free} name={save?label:"Scorching Ray"} version="sheet" occurrence="grant"
    actor={actor} draft={{entities:group?[actor,{...actor,id:"ally",name:"Ally"}]:[actor]} as CombatEncounterDraft} close={()=>{}} casting={casting}/>);
  return send;
}

it.each([2,3])("pins the level %s pool sequences before choosing recipients",async level=>{
  const send=paidFixture([2,3]);
  await screen.findByText(/L2 · 2\/3/);
  fireEvent.click(screen.getByRole("button",{name:"Cast Scorching Ray"}));
  fireEvent.click(await screen.findByRole('button',{name:new RegExp('Level '+level+' ·')}));
  await screen.findByText(new RegExp((level+1)+' attacks'));
  expect(send.mock.lastCall?.[0]).toMatchObject({slot:level,sequences:{2:5,3:8}});
  expect(screen.queryByText(/Level 1/)).toBeNull();
});
it("shows the sole funded level directly on the target step",async()=>{
  paidFixture([3],[{...balances[0],remaining:0},balances[1]]);
  fireEvent.click(screen.getByRole("button",{name:"Cast Scorching Ray"}));
  await screen.findByText(/4 attacks/);
  expect(screen.getByText(/Level 3 · 1 slot/)).toBeTruthy();
  fireEvent.click(screen.getByText('Change'));
  await screen.findByRole('button',{name:/Level 3 · 1\/2/});
  expect(screen.queryByRole('button',{name:/Level 2/})).toBeNull();
});
it("does not infer full slots from capacity",async()=>{
  const send=paidFixture([],balances.map(p=>({...p,remaining:null})) as any);
  fireEvent.click(screen.getByRole("button",{name:"Cast Scorching Ray"}));
  const save=await screen.findByRole('button',{name:'Save counts'});
  expect((save as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByLabelText('Level 2 slot 2'));
  fireEvent.click(screen.getByText('None left'));
  fireEvent.click(save);
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({adjust:{2:2,3:0},sequences:{2:5,3:8}}));
});

it('confirms touch range and components with a funded single-target save',async()=>{
  const send=paidFixture([2],balances,true);
  fireEvent.click(screen.getByRole('button',{name:'Cast Inflict Wounds'}));
  await screen.findByText('Touch · V, S');
  expect(screen.queryByText(/ft radius/)).toBeNull();
  fireEvent.click(screen.getByLabelText('Target Wizard'));
  fireEvent.change(screen.getByLabelText('Wizard save bonus'),{target:{value:'2'}});
  fireEvent.click(screen.getByText(/Confirm range & components/));
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({slot:2,requirements_checked:true}));
});

import {SavedAreaConsequence} from './AreaConsequence';
import saveCatalog from './saveCatalog.json';
it('restores an object consequence by program independently of creature saves',()=>{
  const program=(name:string)=>saveCatalog.rows.find(r=>r.name===name)!.program;
  const view=render(<SavedAreaConsequence artifact={program('Circle of Death')}/>);
  expect(screen.queryByRole('status')).toBeNull();
  for(const name of ['Burning Hands','Fireball']){
    view.rerender(<SavedAreaConsequence artifact={program(name)}/>);
    expect(screen.getByRole('status')).toHaveTextContent('Flammable objects in the area start burning unless worn or carried.');
  }
});
it('shows the sphere radius and object consequence during targeting',async()=>{
  const area_effect=saveCatalog.rows.find(r=>r.name==='Fireball')!.save.area_effect;
  paidFixture([3],balances,true,{shape:'sphere',extent:20,area_effect},'Fireball');
  fireEvent.click(screen.getByRole('button',{name:'Cast Fireball'}));
  await screen.findByText(/20 ft radius sphere/);
  expect(screen.getByText(/Flammable objects/)).toBeTruthy();
});
import historical from './priorAreaReceipts.json';
it('restores retired object notices without offering their programs',()=>{
  const view=render(<SavedAreaConsequence/>);
  expect(historical.map(row=>row.program)).toEqual(expect.arrayContaining([
    '1e67eeea0b7c9b08d8d07eb395c47d6b9597563a4bb21101dd891d25db50e327',
    '1a5c540b3a2044a01d3f6c69a4df36b8a9517560fa3b2eb97ef20748ffa556be',
  ]));
  for(const row of historical){
    expect(saveCatalog.rows.some(r=>r.program===row.program)).toBe(false);
    view.rerender(<SavedAreaConsequence artifact={row.program}/>);
    expect(screen.getByRole('status')).toHaveTextContent(/Flammable objects/);
  }
});
it('shows length and width without an invented object consequence',async()=>{
  paidFixture([3],balances,true,{shape:'line',extent:100,width:5},'Lightning Bolt');
  fireEvent.click(screen.getByRole('button',{name:'Cast Lightning Bolt'}));
  await screen.findByText(/100 ft long × 5 ft wide line/);
  expect(screen.queryByText(/Flammable objects/)).toBeNull();
});
it('targets a single visible recipient without saves or defense choices',async()=>{
  const send=paidFixture([3],balances,true,{healing:true,area:false,count:1,range:"60 feet",visible:true,modifier:4,dice_count:6,sides:4,casting_time:'Bonus Action'},'Healing Word');
  fireEvent.click(screen.getByRole('button',{name:'Cast Healing Word'}));
  await screen.findByText(/Restore 6d4/);
  expect(screen.getByText(/Visible creature/)).toBeTruthy();
  fireEvent.click(screen.getByLabelText('Target Wizard'));
  expect(screen.queryByText(/Modifiers & defenses/)).toBeNull();
  expect(screen.queryByLabelText(/save bonus/)).toBeNull();
  fireEvent.click(screen.getByText(/Confirm · Roll healing/));
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({slot:3,requirements_checked:true}));
});

import {castSummary,damageBreakdown} from './castSummary';
it('reports net HP restored from the same before-image used for undo',()=>{
  const draft={entities:[{id:'ally',hp:40}],last_cast:{damage:0,before:{ally:{hp:37}}}} as unknown as CombatEncounterDraft;
  expect(castSummary(draft)).toBe('3 HP restored');
});
it('distinguishes a zero-point heal from a miss',()=>{
  const draft={entities:[],last_cast:{damage:0,artifact:saveCatalog.recovery[0].program}} as unknown as CombatEncounterDraft;
  expect(castSummary(draft)).toBe('0 HP restored');
  draft.last_cast!.artifact='miss';
  expect(castSummary(draft)).toBe('0 damage');
});

it.each([['Roll once','shared'],['Roll per creature','individual']])('requires a table choice for multiple recipients %s',async(label,mode)=>{
  const send=paidFixture([3],balances,true,{healing:true,area:false,count:6,radius:30,range:'60 feet',dice_count:5,sides:8},'Recovery',true);
  fireEvent.click(screen.getByRole('button',{name:'Cast Recovery'}));
  await screen.findByText(/Visible point/);
  fireEvent.click(screen.getByLabelText('Target Wizard'));
  fireEvent.click(screen.getByLabelText('Target Ally'));
  expect((screen.getByText(/Confirm · Roll healing/) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByText(label));
  fireEvent.click(screen.getByLabelText('Target Ally'));
  expect(screen.queryByText(/Healing dice/)).toBeNull();
  fireEvent.click(screen.getByLabelText('Target Ally'));
  expect((screen.getByText(/Confirm · Roll healing/) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByText(label));
  fireEvent.click(screen.getByText(/Confirm · Roll healing/));
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({roll_mode:mode,requirements_checked:true}));
});

it('keeps direct sight confirmation and cover separate from the save bonus',async()=>{
  const send=paidFixture([],balances,true,{ability:"dexterity",count:1,direct:{visible:true,blocked:['total'],save_bonus:{none:0,half:0,three_quarters:0}}},'Direct',false,true);
  fireEvent.click(screen.getByRole('button',{name:'Cast Direct'}));
  expect(await screen.findByText(/Confirm sight, range .*Roll damage/)).toBeDisabled();
  fireEvent.click(await screen.findByLabelText('Target Wizard'));
  fireEvent.change(screen.getByLabelText('Wizard save bonus'),{target:{value:'2'}});
  const confirm=screen.getByText(/Confirm sight, range/) as HTMLButtonElement;
  expect(confirm.disabled).toBe(true);
  fireEvent.click(screen.getByText('Half'));
  expect(screen.getByText(/Cover gives no bonus/)).toBeTruthy();
  fireEvent.click(confirm);
  await waitFor(()=>expect(send.mock.lastCall?.[0].requirements_checked).toBe(true));
  expect(send.mock.lastCall?.[0].slot).toBeUndefined();
  expect(Object.values(send.mock.lastCall?.[0].rulings)).toMatchObject([{modifier:2,cover:'half'}]);
});

it('names a pushed creature even with no HP change',()=>{
  render(<SavedAreaConsequence entities={[{id:'x',name:'Keeper'} as any]} consequences={[
    {kind:'push_away',target:'x',feet:10},{kind:'push_unsecured_inside_away',feet:10},{kind:'audible',feet:300}
  ]}/>);
  const notice=screen.getByRole('status');
  expect(notice).toHaveTextContent('Push Keeper 10 ft away');
  expect(notice).toHaveTextContent('unsecured objects entirely inside');
  expect(notice).toHaveTextContent('Audible within 300 ft.');
});

it('distinguishes identical names by roster position on a failed save',()=>{
  const entities=[{id:'a',name:'Goblin'},{id:'b',name:'Goblin'}] as CombatEncounterDraft['entities'];
  render(<SavedAreaConsequence entities={entities} consequences={[{kind:'push_away',target:'b',feet:10}]}/>);
  expect(screen.getByRole('status')).toHaveTextContent('Push Goblin · #2 10 ft away');
});

it('shows the chosen cube origin and independent outcomes before rolling',async()=>{
  const save=saveCatalog.rows.find(row=>row.name==='Thunderwave')!.save;
  paidFixture([3],balances,true,save,'Cube');
  fireEvent.click(screen.getByRole('button',{name:'Cast Cube'}));
  await screen.findByText(/15 ft cube/);
  expect(screen.getByText(/origin on a face/)).toBeTruthy();
  expect(screen.getByText('Push 10 ft away on failure.')).toBeTruthy();
  expect(screen.getByText(/unsecured objects entirely inside/)).toBeTruthy();
  expect(screen.getByText('Audible within 300 ft.')).toBeTruthy();
});

it('uses the linked area limits and counts each creature once',async()=>{
  const save=saveCatalog.rows.find(row=>row.save.shape==='adjacent_cubes')!.save;
  paidFixture([3],balances,true,save,'Union');
  fireEvent.click(screen.getByRole('button',{name:'Cast Union'}));
  await screen.findByText(/Up to 10 × 10 ft cubes/);
  expect(screen.getByText(/Select each creature once/)).toBeTruthy();
  expect(screen.queryByText(/origin on a face/)).toBeNull();
});

it('offers a condition save with independent immunity and no damage choice',async()=>{
  const row=saveCatalog.rows.find(r=>r.name==='Color Spray')!;
  const send=paidFixture([2],balances,true,row.save,row.name,true);
  fireEvent.click(screen.getByRole('button',{name:'Cast Color Spray'}));
  fireEvent.click(await screen.findByLabelText('Target Ally'));
  expect(screen.getByText(/Blinded until the end of your next turn/)).toBeVisible();
  expect(screen.queryByText('Modifiers & defenses')).toBeNull();
  const roll=screen.getByText(/Roll saves/);
  expect(roll).toBeDisabled();
  fireEvent.change(screen.getByLabelText('Ally save bonus'),{target:{value:'0'}});
  fireEvent.click(screen.getByLabelText('Immune to Blinded'));
  fireEvent.click(roll);
  await waitFor(()=>expect(send.mock.calls.at(-1)![0].rulings.ally.defense).toBe('immunity'));
});

it('keeps condition immunity independent from damage defenses on a paid hit',async()=>{
  const send=paidFixture([2],balances,false,{count:1,on_hit:{kind:'condition',name:'Poisoned'}});
  fireEvent.click(screen.getByRole('button',{name:'Cast Scorching Ray'}));
  fireEvent.click(await screen.findByLabelText('Target Wizard'));
  fireEvent.click(screen.getByLabelText('Immune to Poisoned'));
  fireEvent.click(screen.getByText('Modifiers & damage defenses'));
  fireEvent.click(screen.getByLabelText('resistance'));
  fireEvent.click(screen.getByText(/Roll attacks/));
  await waitFor(()=>expect(Object.values(send.mock.lastCall?.[0].rulings)).toMatchObject([{condition_immune:true,defense:'resistance'}]));
});

it('offers the current buffer and the rolled value without target selection',async()=>{
  const actor=playerActor({pc_id:'test',revision:1,operation_id:crypto.randomUUID(),created_at:'',
    digest:'a'.repeat(64),sheet:fromFields([{CharacterName:'Wizard'}])},'native');
  const send=vi.fn(async(x:any)=>x.answers.length===2?{status:'saved'}:{status:'ask',request:'r'+x.answers.length,pools:balances,
    decision:!x.slot?{kind:'slot',options:[2]}:x.answers.length?{kind:'replacement',current:18,offer:12}:
      {kind:'temporary',count:2,sides:4,modifier:9,current:18,components:'V, S, M',casting_time:'Action'}});
  render(<AttackCast inspecting paid name="Ward" actor={actor} occurrence="self" version="sheet"
    casting={{key:'self',send} as unknown as Casting} close={()=>{}} draft={{entities:[actor]} as CombatEncounterDraft}/>);
  fireEvent.click(screen.getByRole('button',{name:'Cast Ward'}));
  const dice=await screen.findAllByLabelText('d4');
  expect(screen.queryByLabelText('Target Wizard')).toBeNull();
  dice.forEach((el,i)=>fireEvent.change(el,{target:{value:String(i+1)}}));
  fireEvent.click(screen.getByText(/Compare →/));
  expect(await screen.findByText('Keep 18')).toBeTruthy();
  fireEvent.click(screen.getByText('Take 12'));
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({targets:[],requirements_checked:true,answers:[
    {request:'r0',value:{faces:[1,2]}},{request:'r1',value:'take_new'}]}));
});

it('keeps the first pick as anchor even when the roster orders it last',async()=>{
  paidFixture([],balances,true,{count:7,selection:{first_range_feet:150,secondary_from_first_feet:30,first_visible_required:true},
    direct:{visible:false,blocked:['total'],save_bonus:{none:0,half:2,three_quarters:5}}},'Linked',true,true);
  fireEvent.click(screen.getByRole('button',{name:'Cast Linked'}));
  fireEvent.click(await screen.findByLabelText('Target Ally'));
  fireEvent.click(screen.getByLabelText('Target Wizard'));
  expect(screen.getByText(/First · Ally.*30 ft/)).toBeTruthy();
  expect(screen.queryByText(/more than four/)).toBeNull();
  fireEvent.click(screen.getByLabelText('Remove attack from Ally'));
  expect(screen.getByText(/visible first target within 150 ft/)).toBeTruthy();
  expect(screen.queryByLabelText('Wizard save bonus')).toBeNull();
});

it('explains the marker only for lethal damage',async()=>{
  paidFixture([],balances,true,{shape:'cone',extent:60,on_death:{kind:'frozen_statue',until:'thawed'}},'Lethal',false,true);
  fireEvent.click(screen.getByRole('button',{name:'Cast Lethal'}));
  expect(await screen.findByText(/Creatures killed become frozen statues/)).toBeTruthy();
});

it.each(['one','all'])('uses live condition choices with no healing roll: %s',async mode=>{
  const send=paidFixture([3],balances,true,{healing:true,area:false,count:1,
    removal:{mode,names:['Blinded','Poisoned']},matches:{ally:{choices:['Blinded','Poisoned'],restored:0}},
    amount:mode==='all'?70:0,casting_time:'Action'},'Recovery',true);
  fireEvent.click(screen.getByRole('button',{name:'Cast Recovery'}));
  fireEvent.click(await screen.findByLabelText('Target Ally'));
  const cast=screen.getByText('Cast · Level 3');
  if(mode==='one'){
    expect(cast).toBeDisabled();
    fireEvent.click(screen.getByRole('button',{name:'Poisoned'}));
    expect(cast).toBeEnabled();
    fireEvent.click(screen.getByLabelText('Target Wizard'));
    expect(cast).toBeDisabled();
    fireEvent.click(screen.getByLabelText('Target Ally'));
    expect(cast).toBeDisabled();
    fireEvent.click(screen.getByRole('button',{name:'Blinded'}));
  }else expect(screen.getByText('Ends Blinded, Poisoned')).toBeTruthy();
  expect(screen.queryByText(/Roll healing/)).toBeNull();
  fireEvent.click(cast);
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({targets:['ally'],requirements_checked:true}));
  expect(send.mock.lastCall?.[0].rulings.ally.remove).toBe(mode==='one'?'Blinded':undefined);
});

it.each([['regain_hp','cannot regain HP until the end of your next turn'],
  ['opportunity_attack','cannot make Opportunity Attacks until the start of its next turn']])(
  'shows exact melee hit terms for %s on a synthetic action',async(operation,description)=>{
  paidFixture([2],balances,false,{count:1,on_hit:{kind:'prevent',operation},range:'Touch',components:'V, S'});
  fireEvent.click(screen.getByRole('button',{name:'Cast Scorching Ray'}));
  expect(await screen.findByText(new RegExp(description))).toBeVisible();
  expect(screen.queryByText(/Speed and special speeds/)).toBeNull();
});

it('asks for the type without assuming no and skips a forced initial save',async()=>{
  const send=paidFixture([2],balances,true,{count:1,visible:true,type_save:{type:'Plant',op:'fail'}},'Blight');
  fireEvent.click(screen.getByRole('button',{name:'Cast Blight'}));
  fireEvent.click(await screen.findByLabelText('Target Wizard'));
  const confirm=screen.getByText(/Confirm sight, range & components/) as HTMLButtonElement;
  expect(confirm.disabled).toBe(true);
  fireEvent.click(screen.getByRole('button',{name:'No'}));
  fireEvent.change(screen.getByLabelText('Wizard save bonus'),{target:{value:'2'}});
  fireEvent.click(screen.getByRole('button',{name:'Yes'}));
  expect(screen.queryByLabelText('Wizard save bonus')).toBeNull();
  fireEvent.click(confirm);
  await waitFor(()=>expect(Object.values(send.mock.lastCall?.[0].rulings??{})).toMatchObject([{type_answer:{tag:'Plant',matches:true}}]));
});

it('retains separate damage defenses and requires the area save bonus',async()=>{
  const mixed={types:['Fire','Radiant'],radius:10,height:40};
  const send=paidFixture([2],balances,true,{mixed,radius:10},'Mixed');
  fireEvent.click(screen.getByRole('button',{name:'Cast Mixed'}));
  fireEvent.click(await screen.findByLabelText('Target Wizard'));
  fireEvent.click(screen.getByText('Modifiers & defenses'));
  fireEvent.click(screen.getAllByLabelText('resistance')[0]);
  fireEvent.click(screen.getAllByLabelText('immunity')[1]);
  const confirm=screen.getByText(/Confirm range & components/) as HTMLButtonElement;
  expect(confirm.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText('Wizard save bonus'),{target:{value:'0'}});
  fireEvent.click(confirm);
  await waitFor(()=>expect(Object.values(send.mock.lastCall?.[0].rulings??{})).toMatchObject([{defenses:{Fire:'resistance',Radiant:'immunity'}}]));
});

it('submits mixed rolls in quoted order only after both pools are valid',async()=>{
  const mixed={types:['Fire','Radiant'],radius:10,height:40};
  const send=paidFixture([2],balances,true,{kind:'damage',mixed,shared:true,count:2,sides:6},'Mixed');
  fireEvent.click(screen.getByRole('button',{name:'Cast Mixed'}));
  const fire=await screen.findByLabelText('Fire dice');
  const submit=screen.getByText('Resolve →') as HTMLButtonElement;
  fireEvent.click(screen.getByLabelText('Roll Fire'));
  fireEvent.change(screen.getByLabelText('Radiant dice'),{target:{value:'3 7'}});
  expect(submit.disabled).toBe(true);
  fireEvent.change(fire,{target:{value:'6, 1'}});
  fireEvent.change(screen.getByLabelText('Radiant dice'),{target:{value:'3 2'}});
  fireEvent.click(submit);
  await waitFor(()=>expect(send.mock.lastCall?.[0].answers).toMatchObject([{value:{faces:[6,1,3,2]}}]));
});

it('validates the size and count quoted for each independent pool',async()=>{
  const mixed={types:['Bludgeoning','Cold'],radius:20,height:40};
  const roll_pools=[{type:'Bludgeoning',count:3,sides:10},{type:'Cold',count:4,sides:6}];
  const send=paidFixture([2],balances,true,{kind:'damage',mixed,roll_pools,shared:true,count:3,sides:10},'Variable');
  fireEvent.click(screen.getByRole('button',{name:'Cast Variable'}));
  const first=await screen.findByLabelText('Bludgeoning dice');
  const submit=screen.getByText('Resolve →') as HTMLButtonElement;
  fireEvent.change(first,{target:{value:'10 1 2'}});
  fireEvent.change(screen.getByLabelText('Cold dice'),{target:{value:'3 7 2 5'}});
  expect(submit.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText('Cold dice'),{target:{value:'3 6 2 5'}});
  fireEvent.click(submit);
  await waitFor(()=>expect(send.mock.lastCall?.[0].answers).toMatchObject([{value:{faces:[10,1,2,3,6,2,5]}}]));
});

it('shows next attack against the recipient for a hit',async()=>{
  paidFixture([2],balances,false,{count:1,on_hit:{kind:'next_attack'},range:'120 feet',components:'V, S'});
  fireEvent.click(screen.getByRole('button',{name:'Cast Scorching Ray'}));
  expect(await screen.findByText(/next attack against this creature.*advantage/)).toBeVisible();
});
it('confirms sight or hearing before rolling damage with a save rider',async()=>{
  paidFixture([2],balances,true,{count:1,next_attack:{mode:'disadvantage'},perception:'see_or_hear'},'Blight');
  fireEvent.click(screen.getByRole('button',{name:'Cast Blight'}));
  expect(await screen.findByText(/its next attack.*disadvantage/)).toBeVisible();
  fireEvent.click(screen.getByLabelText('Target Wizard'));
  fireEvent.change(screen.getByLabelText('Wizard save bonus'),{target:{value:'0'}});
  expect((screen.getByText(/Confirm sight or hearing, range & components/) as HTMLButtonElement).disabled).toBe(false);
});

it('describes each original damage occurrence independently on Undo',()=>{
  const impacts=[0,2].map(index=>({source:'a',target:'b',index,taken:5}));
  const draft={entities:[{id:'a',name:'Mage'},{id:'b',name:'Knight'}],last_cast:{impacts}} as unknown as CombatEncounterDraft;
  expect(damageBreakdown(draft)).toBe('Mage → Knight · 5 damage\nMage → Knight · 5 damage');
  draft.entities[1].name='Mage';
  expect(damageBreakdown(draft)).toContain('Mage · #1 → Mage · #2 · 5 damage');
  draft.last_cast!.undone=true;
  expect(damageBreakdown(draft)).toBeUndefined();
  expect(damageBreakdown({...draft,last_cast:undefined})).toBeUndefined();
});

it("confirms touch once for the selected creatures without a roll",async()=>{
  const send=paidFixture([2,3],balances,true,{area:false,timed:true,count:2,seconds:3600,change:{feet:10}},"Longstrider",true);
  await screen.findByText(/L2 · 2\/3/);
  fireEvent.click(screen.getByRole("button",{name:"Cast Longstrider"}));
  fireEvent.click(await screen.findByRole("button",{name:/Level 2 ·/}));
  await screen.findByText(/Speed \+10 ft · 1 hr/);
  for(const name of ["Wizard","Ally"])fireEvent.click(screen.getByRole("button",{name:"Target "+name}));
  fireEvent.click(screen.getByRole("button",{name:"Cast · Level 2 · 2/2"}));
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({slot:2,targets:[expect.any(String),"ally"],requirements_checked:true,rulings:{},answers:[]}));
});

it("requires fresh consent after retargeting a consumed material cast",async()=>{
  const pools=[{level:6,capacity:1,remaining:1,sequence:1}];
  const send=paidFixture([6],pools,true,{area:false,timed:true,count:1,requires_willing:true,
    seconds:3600,change:{feet:120},material:{minimum_gp:25,consumed:true}},"True Seeing",true);
  await screen.findByText(/L6 · 1\/1/);
  fireEvent.click(screen.getByRole("button",{name:"Cast True Seeing"}));
  const submit=await screen.findByRole("button",{name:/Cast · Level 6/});
  for(const name of ["Wizard","Ally"]){
    fireEvent.click(screen.getByRole("button",{name:"Target "+name}));
    expect(submit).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/is willing and in reach/));
    expect(submit).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/Consume material/));
    expect(submit).toBeEnabled();
  }
  fireEvent.click(submit);
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({slot:6,targets:["ally"],willing:true,consume_material:true}));
});

import {SightCheck} from './SightCheck';
it('checks all saved grants for the recipient and clears the previous distance',async()=>{
  const settle=vi.fn().mockResolvedValueOnce({senses:[{visual_illusion_save:'automatic_success'}]})
    .mockResolvedValueOnce({senses:[]});
  const active=['one','two'].map(id=>({id,target_ids:['scout'],sense:{feet:120}})) as import('./ongoingEffects').OngoingEffect[];
  const sight=(n:number)=><SightCheck active={active.slice(0,n)} recipient="scout" name="Scout" settle={settle}/>;
  const {rerender}=render(sight(2));
  fireEvent.click(screen.getByText('Check sight · Scout'));
  const input=screen.getByRole('spinbutton',{name:'Distance (ft)'});
  const query=screen.getByRole('button',{name:'Check range'});
  expect(query).toBeDisabled();
  fireEvent.change(input,{target:{value:'120'}});
  fireEvent.click(query);
  await screen.findByText(/Automatically succeed on saves/);
  expect(settle).toHaveBeenCalledWith({sight:'scout',distance_feet:120});
  fireEvent.change(input,{target:{value:'151'}});
  expect(screen.queryByText(/Automatically succeed on saves/)).toBeNull();
  fireEvent.click(query);
  await screen.findByText(/Outside all active/);
  rerender(sight(1));
  expect(screen.queryByText(/Outside all active/)).toBeNull();
});

it('ignores a late grant from an earlier encounter revision',async()=>{
  const record:api.Snapshot={pc_id:'pc',revision:2,operation_id:crypto.randomUUID(),created_at:'',
    digest:'a'.repeat(64),sheet:fromFields([{CharacterName:'Test','CLASS  LEVEL':'Sorcerer 6'}])};
  const actor=playerActor(record,'w');
  vi.spyOn(api,'roster').mockResolvedValue({sheets:[record],native_world_id:'w'} as api.Catalog);
  vi.spyOn(api,'companion').mockResolvedValue(null);
  vi.spyOn(api,'readCharacter').mockResolvedValue({reading:{interpretation:{version:'b'.repeat(64),review:'accepted'},
    evidence:{spans:[{page:1,id:'occ',text:'Ray of Frost',locator:{field:'spellName1'}}]}}} as api.SavedReading);
  const {act}=await import('@testing-library/react');
  let finish!:()=>void;
  const offers=vi.fn<NonNullable<Casting['offers']>>()
    .mockImplementationOnce(()=>new Promise(resolve=>{finish=()=>resolve([{occurrence:'occ',name:'Ray of Frost',paid:false}])}))
    .mockResolvedValue([]);
  const view=(key:string)=><CombatPlayerSheet world="test" actor={actor} pin={actor.player_sheet!}
    draft={{entities:[actor]} as CombatEncounterDraft} close={()=>{}} casting={{key,offers,send:vi.fn()}}/>;
  const {rerender}=render(view('first'));
  await waitFor(()=>expect(offers).toHaveBeenCalledOnce());
  rerender(view('second'));
  await waitFor(()=>expect(offers).toHaveBeenCalledTimes(2));
  await act(async()=>finish());
  expect(screen.getByRole('button',{name:'Ray of Frost'})).toBeTruthy();
  expect(screen.queryByRole('button',{name:'Cast Ray of Frost'})).toBeNull();
});

it('asks for a tied origin ability and resubmits the reviewed choice',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const actor=playerActor({pc_id:'pc',revision:1,operation_id:crypto.randomUUID(),created_at:'',
    digest:'b'.repeat(64),sheet:fromFields([{CharacterName:'Test','CLASS  LEVEL':'Ranger 6'}])},'w');
  const send=vi.fn().mockResolvedValueOnce({status:'choice',origin:'Infernal',abilities:['Wisdom','Charisma']})
    .mockResolvedValue({status:'hold',reason:'test'});
  render(<AttackCast inspecting name="Fire Bolt" actor={actor} occurrence="row" version="reading"
    casting={{key:'source',send}} close={()=>{}} draft={{entities:[actor]} as CombatEncounterDraft}/>);
  fireEvent.click(screen.getByRole('button',{name:'Cast Fire Bolt'}));
  fireEvent.click(await screen.findByRole('button',{name:'Charisma'}));
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({occurrence:'row',origin_ability:'Charisma'}));
});
it('reviews manual labels for just this cast',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const actor=playerActor({pc_id:'pc',revision:1,operation_id:crypto.randomUUID(),created_at:'',
    digest:'b'.repeat(64),sheet:fromFields([{CharacterName:'Test','CLASS  LEVEL':'Ranger 6'}])},'w');
  const send=vi.fn().mockResolvedValueOnce({status:'review',labels:['Ward'],token:'opaque'})
    .mockResolvedValue({status:'hold',reason:'test'});
  render(<AttackCast state="review" inspecting name="Fire Bolt" actor={actor} occurrence="row" version="reading"
    casting={{key:'source',send}} close={()=>{}} draft={{entities:[actor]} as CombatEncounterDraft}/>);
  fireEvent.click(screen.getByRole('button',{name:'Check Fire Bolt'}));
  fireEvent.click(await screen.findByRole('button',{name:'No effect on this cast'}));
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({occurrence:'row',label_review:'opaque'}));
});

it.each([["Bless",4,null],["Bane",-4,"Charisma"]] as const)("targets a persistent grant for %s", async(name,die,ability)=>{
  const send=paidFixture([2,3],balances,true,{area:false,count:4,ability,roll_grant:{signed_die:die,range_feet:30,seconds:60,visible:!!ability,components:"V, S, M"}},name,true);
  await screen.findByText(/L2 · 2\/3/);
  fireEvent.click(screen.getByRole("button",{name:"Cast "+name}));
  fireEvent.click(await screen.findByRole("button",{name:/Level 2 ·/}));
  fireEvent.click(await screen.findByRole("button",{name:"Target Ally"}));
  const cast=screen.getByRole("button",{name:/Cast · Level 2/});
  if(ability){
    expect(cast).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Ally save bonus"),{target:{value:"0"}});
  }
  fireEvent.click(cast);
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({slot:2,targets:["ally"],requirements_checked:true,rulings:ability?{ally:{modifier:0}}:{},answers:[]}));
});

it('requires confirmation of a graph supplied target type for a recurring grant',async()=>{
  const send=paidFixture([2,3],balances,true,{area:false,count:1,ability:'Wisdom',
    roll_grant:{range_feet:60,seconds:60,visible:true,components:'V, S, M',on_failure:{name:'Paralyzed'},creature_type:'Humanoid'}},'Binding',true);
  await screen.findByText(/L2 · 2\/3/);
  fireEvent.click(screen.getByRole('button',{name:'Cast Binding'}));
  fireEvent.click(await screen.findByRole('button',{name:/Level 2 ·/}));
  fireEvent.click(await screen.findByRole('button',{name:'Target Ally'}));
  fireEvent.change(screen.getByLabelText('Ally save bonus'),{target:{value:'2'}});
  const cast=screen.getByRole('button',{name:/Cast · Level 2/});
  expect(cast).toBeDisabled();
  fireEvent.click(screen.getByLabelText('Confirm Humanoid'));
  fireEvent.click(cast);
  await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({targets:['ally'],rulings:{ally:{type_answer:{tag:'Humanoid',matches:true}}}}));
});

it('uses the derived minimum and requires a willing recipient',async()=>{
 const send=paidFixture([2,3],balances,true,{area:false,count:1,ability:null,
  roll_grant:{modifier:{operator:'minimum',value:17},seconds:3600,range:'Touch',components:'V, S, M',requires_willing:true,concentration:false}},'Ward',true);
 await screen.findByText(/L2 · 2\/3/);
 fireEvent.click(screen.getByRole('button',{name:'Cast Ward'}));
 fireEvent.click(await screen.findByRole('button',{name:/Level 2 ·/}));
 fireEvent.click(await screen.findByRole('button',{name:'Target Ally'}));
 expect(screen.getByText(/AC minimum 17/)).toBeTruthy();
 const cast=screen.getByRole('button',{name:/Cast · Level 2/});
 expect(cast).toBeDisabled();
 fireEvent.click(screen.getByLabelText(/Ally is willing/));
 fireEvent.click(cast);
 await waitFor(()=>expect(send.mock.lastCall?.[0]).toMatchObject({slot:2,targets:['ally'],willing:true,requirements_checked:true,rulings:{}}));
});

import {ArmorProvider,ArmorValue} from './DerivedArmor';
import * as combatApi from './combatApi';

it('shows the server total in both views and keeps the recorded input editable',async()=>{
 const pc=playerActor({pc_id:'p',operation_id:crypto.randomUUID(),revision:1,digest:'a'.repeat(64),
   created_at:'',sheet:fromFields([{CharacterName:'Scout'}])},'w');
 const actor={...pc,id:'b',ac:12};
 const draft={entities:[actor],effects:{active:[{id:'x',name:'Ward',target_ids:['b'],roll_grant:{armor:'elapsed'}}]}} as unknown as CombatEncounterDraft;
 const response={status:'armor',projections:{b:{recorded:12,effective:17,applied:[{id:'x',operator:'minimum',value:17}]}}};
 const request=vi.spyOn(combatApi,'castDecision').mockResolvedValue(response as unknown as Awaited<ReturnType<typeof combatApi.castDecision>>);
 const view=(dirty:boolean)=><ArmorProvider world="w" id="enc" revision={3} draft={draft} dirty={dirty}>
   <ArmorValue entity={actor}><input aria-label="base" defaultValue={actor.ac}/></ArmorValue>
   <span>Target AC <ArmorValue entity={actor}/></span>
 </ArmorProvider>;
 const {rerender}=render(view(false));
 await screen.findByText('Target AC 17');
 expect(request).toHaveBeenCalledTimes(1);
 expect(screen.getByLabelText('base')).toHaveValue('12');
 expect(screen.getByText('Ward minimum 17')).toBeTruthy();
 rerender(view(true));
 expect(screen.queryByText('Target AC 17')).toBeNull();
});

it("requires Dodge visibility, Prone distance and a held spell save before rolling", async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const draft={entities:[{id:"a",name:"Wizard"},{id:"b",name:"Guard",ac:14}],
    effects:{active:["evasion","prone","held"].map(kind=>({
      id:kind,standard:{kind},source_id:"b",target_ids:["b"],concentration:kind==="held"
    }))}} as unknown as CombatEncounterDraft;
  const send=vi.fn().mockResolvedValue({status:"ask",request:"q",decision:{kind:"targets",count:1,eligible:["b"]}});
  render(<AttackCast inspecting name="Fire Bolt" version="sheet" occurrence="o" actor={draft.entities[0]}
    draft={draft} close={()=>{}} casting={{key:"test",send} as Casting}/>);
  fireEvent.click(screen.getByText("Cast"));
  fireEvent.click(await screen.findByLabelText("Target Guard"));
  const roll=screen.getByText(/Roll attacks/);
  expect(roll).toBeDisabled();
  fireEvent.click(screen.getByLabelText("No"));
  expect(roll).toBeDisabled();
  const distance=screen.getByLabelText(/Distance to target/);
  fireEvent.change(distance,{target:{value:"10"}});
  expect(roll).toBeDisabled();
  fireEvent.change(screen.getByLabelText(/Constitution save bonus/),{target:{value:"0"}});
  expect(roll).toBeEnabled();
  fireEvent.change(distance,{target:{value:"-1"}});
  expect(roll).toBeDisabled();
  fireEvent.change(distance,{target:{value:"0"}});
  fireEvent.click(roll);
  expect(send.mock.lastCall?.[0].rulings.b).toMatchObject({save:0,sees_attacker:false,distance_ft:0});
});

it("names the independent account and directs recovery to the character",async()=>{
  const {SlotChoice}=await import("./SlotChoice");
  render(<SlotChoice pools={[{label:"Pact Magic",level:3,remaining:0,capacity:2,sequence:10}]}
    reason="slots" options={[]} choose={vi.fn()} save={vi.fn()}/>);
  expect(screen.getByText("Pact Magic")).toBeTruthy();
  expect(screen.getByText(/Record a rest under Uses/)).toBeTruthy();
  expect(screen.queryByText(/Long rest · fill/)).toBeNull();
});

it('keeps two same-level payers distinct through selection and change',async()=>{
  const rows=[
    {level:2,capacity:2,remaining:1,sequence:9,payer:"pact",label:"Pact Magic"},
    {level:2,capacity:3,remaining:2,sequence:4,payer:"slot:2",label:"Shared"},
  ];
  const send=paidFixture([2],rows);
  fireEvent.click(screen.getByRole("button",{name:"Cast Scorching Ray"}));
  fireEvent.click(await screen.findByRole("button",{name:"Pact Magic · Level 2 · 1/2 left"}));
  await screen.findByText(/Pact Magic · Level 2 · 1 slot/);
  expect(send.mock.lastCall?.[0]).toMatchObject({slot:2,payer:"pact",sequences:{pact:9,"slot:2":4}});
  fireEvent.click(screen.getByText("Change"));
  fireEvent.click(await screen.findByRole("button",{name:"Shared · Level 2 · 2/3 left"}));
  await screen.findByText(/Shared · Level 2 · 1 slot/);
  expect(send.mock.lastCall?.[0]).toMatchObject({slot:2,payer:"slot:2"});
});

it('corrects equal-level balances by account and preserves both sequences',async()=>{
  const {SlotChoice,sequences}=await import("./SlotChoice");
  const rows=[
    {level:2,capacity:2,remaining:null,sequence:0,payer:"pact",label:"Pact Magic"},
    {level:2,capacity:3,remaining:2,sequence:4,payer:"slot:2",label:"Shared"},
  ];
  const save=vi.fn();
  render(<SlotChoice pools={rows} options={[2]} choose={vi.fn()} save={save}/>);
  expect(sequences(rows)).toEqual({pact:0,"slot:2":4});
  expect(screen.queryByRole("button",{name:/Pact Magic · Level 2/})).toBeNull();
  fireEvent.click(screen.getByLabelText("Pact Magic · Level 2 slot 1"));
  expect(screen.getByRole("button",{name:/Shared · Level 2/}).hasAttribute("disabled")).toBe(true);
  fireEvent.click(screen.getByText("Save counts"));
  expect(save).toHaveBeenCalledWith({pact:1,"slot:2":2});
});

it('waits for a choice when a same-level balance is unknown',async()=>{
  const send=paidFixture([2],[
    {level:2,capacity:2,remaining:null,sequence:0,payer:"pact",label:"Pact Magic"},
    {level:2,capacity:3,remaining:2,sequence:4,payer:"slot:2",label:"Shared"},
  ]);
  fireEvent.click(screen.getByRole("button",{name:"Cast Scorching Ray"}));
  const shared=await screen.findByRole("button",{name:"Shared · Level 2 · 2/3 left"});
  expect(screen.getByText("Set remaining slots")).toBeTruthy();
  expect(send.mock.calls.some(([a])=>a.slot)).toBe(false);
  fireEvent.click(shared);
  await screen.findByText(/Shared · Level 2 · 1 slot/);
  expect(send.mock.lastCall?.[0]).toMatchObject({payer:"slot:2",sequences:{pact:0,"slot:2":4}});
});
