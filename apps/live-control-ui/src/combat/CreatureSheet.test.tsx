import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {afterEach, expect, it, vi} from 'vitest';
import {CombatRosterWorkspace} from './CombatRosterWorkspace';
import {CombatPicker,creature} from './CombatPicker';
import {useRuleSource, type Roster} from './ruleRoster';
import * as combat from './combatApi';
import type {CombatEncounterDraft,CombatEncounterRecord} from './combatTypes';
import type {Casting} from './AttackCast';

afterEach(()=>{cleanup();vi.restoreAllMocks();});
const pin={release:'a'.repeat(64),definition:'probe'};
const card={definition:pin.definition,title:'Lookout',hp:13,ac:14,page:300,actions:[
  {key:'watch',title:'Sling',page:301,cost:{amount:1,pool:'action'},bonus:4,
   damage:{average:6,kind:'Force',dice:1,sides:8,modifier:2},distances:{ranged:[40,100],melee:[5]}}]};
const menu:Roster={status:'roster',release:pin.release,actors:[card]};
const rules={value:menu,retry:vi.fn()};
const add=(name:string)=>creature({key:'custom',name,detail:''},null,1)[0];
function scene(){
  const owner={...add('Watcher'),hp:13,max_hp:13,ac:14,rule_actor:pin};
  const victim={...add('Scout'),team:'ally' as const,hp:8,max_hp:8,ac:12};
  const draft:CombatEncounterDraft={schema:'dmb_combat_encounter_draft_v1',title:'Bridge',round:1,
    active_turn_entity_id:owner.id,round_start_entity_id:owner.id,queue_model:'circular_barrel_v1',groups:[],provenance:[],
    entities:[owner,victim]};
  return {owner,victim,draft};
}
it('loads the roster once per encounter, never in generic Combat',async()=>{
  const api=vi.spyOn(combat,'ruleRoster').mockResolvedValue(menu);
  function Reader({id,rev,config}:{id:string;rev:number;config:string}){
    const source=useRuleSource({world_id:'w',encounter_id:id,revision:rev,ruleset:{config_id:config}} as CombatEncounterRecord);
    return <span>{source?.value?.actors[0]?.title}</span>;
  }
  const view=render(<Reader id="a" rev={1} config="generic.manual-tracking"/>);
  expect(api).not.toHaveBeenCalled();
  const board=(id:string,rev:number)=><Reader id={id} rev={rev} config="dnd5e.manual-tracking"/>;
  view.rerender(board('a',1));
  await screen.findByText('Lookout');
  view.rerender(board('a',2));
  expect(api).toHaveBeenCalledTimes(1);
  view.rerender(board('b',1));
  await waitFor(()=>expect(api).toHaveBeenCalledTimes(2));
});
it('keeps typed custom rows separate from explicitly selected SRD copies',async()=>{
  vi.spyOn(globalThis,'fetch').mockRejectedValue(new Error('offline'));
  const append=vi.fn();
  render(<CombatPicker entities={[]} rules={rules} worldId="w" onAdd={append} disabled={false} remainingSlots={5}/>);
  fireEvent.change(screen.getByLabelText('Search combatants'),{target:{value:'Lookout'}});
  fireEvent.click(screen.getByLabelText('Add custom Lookout'));
  await waitFor(()=>expect(append).toHaveBeenCalledTimes(1));
  expect(append.mock.calls[0][0][0].rule_actor).toBeUndefined();
  fireEvent.change(screen.getByLabelText('Search combatants'),{target:{value:'Lookout'}});
  const button=screen.getByLabelText('Add SRD Lookout');
  fireEvent.change(within(button.parentElement!).getByRole('spinbutton'),{target:{value:2}});
  fireEvent.click(button);
  await waitFor(()=>expect(append).toHaveBeenCalledTimes(2));
  const [first,second]=append.mock.calls[1][0];
  expect(first).toMatchObject({name:'Lookout 1',ac:14,hp:13,max_hp:13,rule_actor:pin});
  expect(second.rule_actor).toEqual(pin);
  expect(first.id).not.toBe(second.id);
});
it('uses exact owner, selected mode, tabletop answers, retry and saved allowance state',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {owner,victim,draft}=scene();
  const ask=(kind:string,average?:number)=>({status:'ask',request:kind,decision:{
    kind,pools:[{dice:1,sides:kind==='attack'?20:8}],average}});
  const send=vi.fn().mockResolvedValueOnce(ask('attack')).mockResolvedValueOnce(ask('damage',6))
    .mockRejectedValueOnce(Error('Connection lost')).mockResolvedValueOnce({status:'saved'});
  const board=(rev:number,left:number,release=pin.release)=><CombatRosterWorkspace draft={draft}
    rules={{...rules,value:{...menu,release}}} casting={{send,key:String(rev),allowances:async()=>({
      active:true,balances:[{key:'action',left,label:'Action'}],rulings:[],
    })} as unknown as Casting}
    renderRow={(e,p)=><tr key={e.id}><td>{p.available&&<button onClick={event=>p.open(event.currentTarget)}>{e.name}</button>}</td></tr>}/>;
  const view=render(board(1,1));
  fireEvent.click(screen.getByRole('button',{name:'Watcher'}));
  await waitFor(()=>expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByLabelText('Sling · ranged'));
  const modal=within(screen.getByRole('dialog',{name:'Sling'}));
  fireEvent.click(modal.getByText('Scout'));
  fireEvent.click(modal.getByText(/Enter roll/));
  const face=await modal.findByLabelText(/d20/);
  fireEvent.change(face,{target:{value:17}});
  fireEvent.click(modal.getByText(/Resolve/));
  fireEvent.click(await modal.findByText('Use 6'));
  fireEvent.click(await modal.findByText('Retry'));
  await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull());
  const request=send.mock.calls[2][0];
  expect(request).toMatchObject({actor:owner.id,target:victim.id,strike:'watch',mode:'ranged',
    answers:[{request:'attack',value:[17]},{request:'damage',value:'average'}]});
  expect(send.mock.calls[3][0]).toEqual(request);
  view.rerender(board(2,0));
  await screen.findByText('spent');
  expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(true);
  view.rerender(board(2,0,'f'.repeat(64)));
  expect(screen.queryByLabelText('Sling · ranged')).toBeNull();
  screen.getByText(/Track manually/);
});

it('drops the old retry when the GM changes the target or defense after a failed quote',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {owner,victim,draft}=scene();
  draft.entities.push({...victim,id:'next',name:'Guard'});
  const send=vi.fn().mockRejectedValue(Error('Offline'));
  const casting={send,key:'test',allowances:async()=>({
    active:true,balances:[{key:'action',left:1,label:'Action'}],rulings:[],
  })} as unknown as Casting;
  render(<CombatRosterWorkspace draft={draft} rules={rules} casting={casting}
    renderRow={(e,p)=><tr key={e.id}><td>{e.id===owner.id&&<button onClick={event=>p.open(event.currentTarget)}>Open</button>}</td></tr>}/>);
  fireEvent.click(screen.getByText('Open'));
  await waitFor(()=>expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByLabelText('Sling · ranged'));
  const modal=within(screen.getByRole('dialog',{name:'Sling'}));
  fireEvent.click(modal.getByText('Scout'));
  fireEvent.click(modal.getByText(/Enter roll/));
  await modal.findByText('Retry');
  fireEvent.click(modal.getByText('Guard'));
  expect(modal.queryByText('Retry')).toBeNull();
  fireEvent.click(modal.getByText(/Enter roll/));
  await modal.findByText('Retry');
  expect(send.mock.calls[1][0].target).toBe('next');
  fireEvent.change(modal.getByLabelText('Defense'),{target:{value:'immunity'}});
  expect(modal.queryByText('Retry')).toBeNull();
});

it('binds each defense and damage choice to one attack, and filters grants by saved release',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {owner,draft}=scene();
  const mixed={...card.actions[0],key:'wind',title:'Storm',damage:{components:[
    {kind:'Frost',dice:1,sides:6,modifier:1,average:4},
    {kind:'Mist',fixed:1},
    {kind:'Frost',dice:1,sides:4,modifier:0,average:2}]}};
  const active={...menu,actors:[{...card,actions:[card.actions[0],mixed]}]};
  const ask=(request:string,decision:object)=>({status:'ask',request,decision});
  const send=vi.fn().mockResolvedValueOnce(ask('a',{kind:'attack',pools:[{dice:1,sides:20}]}))
    .mockResolvedValueOnce(ask('b',{kind:'damage',pools:[{dice:1,sides:6}],damage_type:'Frost',average:4}))
    .mockResolvedValueOnce(ask('c',{kind:'damage',pools:[{dice:1,sides:4}],damage_type:'Frost',average:2}))
    .mockResolvedValueOnce({status:'saved'});
  const casting={send,key:'test',allowances:async()=>({
    active:true,balances:[{key:'action',left:1,label:'Action'}],rulings:[],
  })} as unknown as Casting;
  const board=(value:Roster)=><CombatRosterWorkspace draft={draft} rules={{...rules,value}} casting={casting}
    renderRow={(e,p)=><tr key={e.id}><td>{e.id===owner.id&&<button onClick={event=>p.open(event.currentTarget)}>Open</button>}</td></tr>}/>;
  const view=render(board({...active,release:'f'.repeat(64),previous:{[pin.release]:['watch']}}));
  fireEvent.click(screen.getByText('Open'));
  await waitFor(()=>expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(false));
  expect(screen.queryByText('Storm')).toBeNull();
  view.rerender(board(active));
  screen.getByText('+4 to hit · 1d6+1 Frost + 1 Mist + 1d4 Frost');
  fireEvent.click(screen.getByLabelText('Storm · ranged'));
  const modal=within(screen.getByRole('dialog',{name:'Storm'}));
  fireEvent.click(modal.getByText('Scout'));
  fireEvent.change(modal.getByLabelText('Mist defense'),{target:{value:'immunity'}});
  fireEvent.click(modal.getByText(/Enter roll/));
  fireEvent.change(await modal.findByLabelText(/d20/),{target:{value:17}});
  fireEvent.click(modal.getByText(/Resolve/));
  await modal.findByText('Damage · Frost');
  fireEvent.click(modal.getByText('Use 4'));
  fireEvent.click(await modal.findByText('Use 2'));
  await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull());
  expect(send.mock.calls[3][0]).toMatchObject({strike:'wind',defense:{Frost:'normal',Mist:'immunity'},
    answers:[{request:'a',value:[17]},{request:'b',value:'average'},{request:'c',value:'average'}]});
  expect(new Set(send.mock.calls.map(([x])=>x.cast)).size).toBe(1);
});

it.each(['split','finish','cancel','repeat','nearby'])('keeps one parent while choosing whether to %s',async path=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {owner,victim,draft}=scene();
  draft.entities.push({...victim,id:'next',name:'Guard'});
  const repeat={...card.actions[0],key:'burst',title:'Volley',repeat:{title:'Sling',count:2}};
  if(path==='nearby')draft.effects={active:[{id:'test',name:'Prone',source_id:owner.id,target_ids:[victim.id],
    standard:{kind:'prone',origin_action:'watch',until:'removed'}}]} as unknown as CombatEncounterDraft['effects'];
  const value={...menu,actors:[{...card,actions:[{...card.actions[0],on_hit:hitRule},repeat]}]};
  const send=vi.fn()
    .mockResolvedValueOnce({status:'ask',request:'a',decision:{kind:'attack',pools:[{dice:1,sides:20}]}})
    .mockResolvedValueOnce({status:'ask',request:'b',decision:{kind:'next',remaining:1,
      results:[{target:victim.id,hit:true,hp:path==='split'?0:3}]}})
    .mockResolvedValueOnce({status:'saved'});
  const casting={send,key:'test',allowances:async()=>({
    active:true,balances:[{key:'action',left:1,label:'Action'}],rulings:[],
  })} as unknown as Casting;
  render(<CombatRosterWorkspace draft={draft} rules={{...rules,value}} casting={casting}
    renderRow={(e,p)=><tr key={e.id}><td>{e.id===owner.id&&<button onClick={event=>p.open(event.currentTarget)}>Open</button>}</td></tr>}/>);
  fireEvent.click(screen.getByText('Open'));
  await waitFor(()=>expect((screen.getByLabelText('Volley · ranged') as HTMLButtonElement).disabled).toBe(false));
  screen.getByText('Volley · 2 × Sling');
  fireEvent.click(screen.getByLabelText('Volley · ranged'));
  const modal=within(screen.getByRole('dialog',{name:'Volley'}));
  expect((modal.getByLabelText('Defense') as HTMLSelectElement).disabled).toBe(true);
  fireEvent.click(modal.getByText('Scout'));
  expect((modal.getByLabelText('Defense') as HTMLSelectElement).disabled).toBe(false);
  if(path==='nearby')fireEvent.click(modal.getByLabelText('No'));
  fireEvent.change(modal.getByLabelText('Defense'),{target:{value:'resistance'}});
  fireEvent.click(modal.getByText(/Enter roll/));
  fireEvent.change(await modal.findByLabelText(/d20/),{target:{value:17}});
  fireEvent.click(modal.getByText(/Resolve/));
  await modal.findByText(/Attack 2 of 2/);
  if(path==='split'){
    expect(modal.queryByText('Scout')).toBeNull();
    fireEvent.click(modal.getByText('Guard'));
    fireEvent.click(modal.getByText(/melee · Reach/));
    fireEvent.click(modal.getByText(/Enter roll/));
    expect(send.mock.calls[2][0]).toMatchObject({mode:'melee',target:'next',defense:'normal',
      prior:[{target:victim.id,defense:'resistance',answers:[{request:'a',value:[17]}]}]});
  }else if(path==='finish'){
    fireEvent.click(modal.getByText('Finish after 1'));
    expect(send.mock.calls[2][0]).toEqual({...send.mock.calls[1][0],finish:true});
  }else if(path==='nearby'){
    fireEvent.click(modal.getByLabelText('Yes'));
    fireEvent.click(modal.getByText(/Enter roll/));
    expect(send.mock.calls[2][0]).toMatchObject({close:true,prior:[{close:false}]});
  }else if(path==='repeat'){
    expect(modal.getByText('✓ Scout').parentElement?.textContent).toContain('3 HP');
    expect((modal.getByLabelText('Defense') as HTMLSelectElement).disabled).toBe(true);
    fireEvent.click(modal.getByText(/Enter roll/));
    expect(send.mock.calls[2][0]).toMatchObject({target:victim.id,defense:'resistance',answers:[]});
  }else{
    fireEvent.click(modal.getByLabelText('Cancel attack'));
    expect(send).toHaveBeenCalledTimes(2);
  }
  await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull());
  expect(new Set(send.mock.calls.map(([x])=>x.cast)).size).toBe(1);
});

it.each(['switch','finish','previous','incomplete','retry'])('links choices to installed attacks · %s',async path=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {owner,victim,draft}=scene();
  const first=card.actions[0];
  const second={...first,key:'lash',title:'Whip',bonus:5,distances:{melee:[10]},
    damage:{kind:'Cold',fixed:3}};
  const combination={key:'pair',title:'Flurry',cost:first.cost,page:301,count:2,options:[first.key,second.key]};
  const value={...menu,actors:[{...card,actions:path==='incomplete'?[first]:[first,second],combinations:[combination]}],
    ...(path==='previous'?{release:'b'.repeat(64),previous:{[pin.release]:[first.key,second.key]}}:{})};
  const send=vi.fn()
    .mockResolvedValueOnce({status:'ask',request:'a',decision:{kind:'attack',pools:[{dice:1,sides:20}]}})
    .mockResolvedValueOnce({status:'ask',request:'b',decision:{kind:'next',remaining:1,
      results:[{target:victim.id,hit:false,hp:null}]}});
  if(path==='retry')send.mockRejectedValueOnce(new Error('Check the roll'));
  send.mockResolvedValueOnce({status:'saved'});
  const casting={send,key:'test',allowances:async()=>({
    active:true,balances:[{key:'action',left:1,label:'Action'}],rulings:[],
  })} as unknown as Casting;
  render(<CombatRosterWorkspace draft={draft} rules={{...rules,value}} casting={casting}
    renderRow={(e,p)=><tr key={e.id}><td>{e.id===owner.id&&<button onClick={event=>p.open(event.currentTarget)}>Open</button>}</td></tr>}/>);
  fireEvent.click(screen.getByText('Open'));
  await waitFor(()=>expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(false));
  if(path==='previous'||path==='incomplete'){
    expect(screen.queryByText(/Flurry/)).toBeNull();
    return;
  }
  fireEvent.click(screen.getByLabelText('Flurry · Sling'));
  const modal=within(screen.getByRole('dialog',{name:'Flurry'}));
  fireEvent.click(modal.getByText('Scout'));
  fireEvent.click(modal.getByLabelText(/Long range/));
  fireEvent.change(modal.getByLabelText('Cold defense'),{target:{value:'resistance'}});
  fireEvent.click(modal.getByText(/Enter roll/));
  fireEvent.change(await modal.findByLabelText(/d20/),{target:{value:2}});
  fireEvent.click(modal.getByText(/Resolve/));
  await modal.findByText(/Attack 2 of 2/);
  modal.getByText(/1 · Sling · Scout · Miss/);
  if(path==='retry'){
    fireEvent.click(modal.getByText(/Enter roll/));
    await modal.findByText('Retry');
  }
  fireEvent.click(modal.getByText('Whip'));
  expect(modal.queryByText('Retry')).toBeNull();
  modal.getByText(/\+5 to hit · 3 Cold/);
  modal.getByText(/Reach 10 ft/);
  expect(modal.queryByLabelText(/Long range/)).toBeNull();
  expect((modal.getByLabelText('Cold defense') as HTMLSelectElement).disabled).toBe(true);
  if(path==='finish'){
    fireEvent.click(modal.getByText('Finish after 1'));
    expect(send.mock.calls[2][0]).toEqual({...send.mock.calls[1][0],finish:true});
  }else{
    fireEvent.click(modal.getByText(/Enter roll/));
    const defense={Force:'normal',Cold:'resistance'};
    expect(send.mock.calls.at(-1)![0]).toMatchObject({cast:send.mock.calls[0][0].cast,answers:[],strike:'pair',child:'lash',mode:'melee',target:victim.id,
      defense,long_range:false,prior:[{child:'watch',mode:'ranged',defense,long_range:true,answers:[{request:'a',value:[2]}]}]});
  }
  await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull());
});

const hitRule={when:{property:'size',domain:['Small','Large','Huge'],accept:['Small','Large']},
  grant:{label:'Prone',until:'stand' as const,near:6,stand:2,crawl:1}};
function proneSheet(bound:boolean,down:'owner'|'victim'|'none'){
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {owner,victim,draft}=scene();
  if(bound)draft.entities[1]={...victim,rule_actor:pin};
  if(down!=='none'){
    draft.effects={active:[{id:'test',name:'Prone',source_id:down==='owner'?victim.id:owner.id,
      target_ids:[down==='owner'?owner.id:victim.id],standard:{kind:'prone',origin_action:'watch',until:'removed'}}]} as unknown as CombatEncounterDraft['effects'];
  }
  const send=vi.fn().mockResolvedValue({status:'saved'});
  const casting={send,key:'r',allowances:async()=>({
    active:true,balances:[{key:'action',left:1,label:'Action'}],rulings:[],
  })} as unknown as Casting;
  const custom={...card,subject:{properties:{size:['Small','Large']},immunities:{Prone:false},speed:30},
    actions:[{...card.actions[0],on_hit:hitRule}]};
  const show=()=> <CombatRosterWorkspace draft={draft} rules={{...rules,value:{...menu,actors:[custom]}}} casting={casting}
    renderRow={(e,p)=><tr key={e.id}><td>{e.id===owner.id&&<button onClick={event=>p.open(event.currentTarget)}>Open</button>}</td></tr>}/>;
  const view=render(show());
  fireEvent.click(screen.getByText('Open'));
  return {send,draft,victim,owner,casting,rerender:()=>view.rerender(show())};
}

it.each([true,false])('asks only for missing target facts, bound = %s',async bound=>{
  const {send}=proneSheet(bound,'none');
  await waitFor(()=>expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByLabelText('Sling · ranged'));
  const modal=within(screen.getByRole('dialog',{name:'Sling'}));
  modal.getByText('Prone on hit · Large or smaller');
  fireEvent.click(modal.getByText('Scout'));
  if(bound){
    modal.getByText('Small or Large');
    expect(modal.queryByText('Target size')).toBeNull();
  }else{
    fireEvent.click(modal.getByText(/Enter roll/));
    expect(send).not.toHaveBeenCalled();
    fireEvent.click(modal.getByLabelText('Small'));
    fireEvent.click(modal.getByLabelText('No'));
  }
  fireEvent.click(modal.getByText(/Enter roll/));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));
  const body=send.mock.calls[0][0];
  if(bound)expect(body).not.toHaveProperty('property_value');
  else expect(body).toMatchObject({property_value:'Small',immune:false});
});

it('binds near only when the delivery spans the posture threshold',async()=>{
  const {send}=proneSheet(true,'victim');
  await waitFor(()=>expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(false));
  expect(screen.queryByText('Stand up')).toBeNull();
  fireEvent.click(screen.getByLabelText('Sling · ranged'));
  const modal=within(screen.getByRole('dialog',{name:'Sling'}));
  fireEvent.click(modal.getByText('Scout'));
  modal.getByText('Target prone · within 6 ft?');
  fireEvent.click(modal.getByLabelText('Yes'));
  fireEvent.click(modal.getByLabelText(/Long range/));
  expect(modal.queryByText(/within 6 ft/)).toBeNull();
  fireEvent.click(modal.getByText(/Enter roll/));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));
  expect(send.mock.calls[0][0]).not.toHaveProperty('close');
});

it('uses standard posture and keeps the printed speed on the server',async()=>{
  const {send,owner}=proneSheet(true,'owner');
  await waitFor(()=>expect((screen.getByText('Stand up') as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByText('Stand up'));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));
  expect(send.mock.calls[0][0]).toMatchObject({actor:owner.id,form:'posture',facts:{}});
});

it('allows a custom target to stand with observed speed on its own turn',async()=>{
  const {send,victim,draft,rerender}=proneSheet(false,'victim');
  draft.active_turn_entity_id=victim.id;
  rerender();
  fireEvent.change(screen.getByLabelText('Speed (ft)'),{target:{value:'25'}});
  fireEvent.click(screen.getByText('Stand up'));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));
  expect(send.mock.calls[0][0]).toMatchObject({actor:victim.id,form:'posture',facts:{speed:25}});
});

it('clears long range when a different target needs an independent proximity check',async()=>{
  const {draft,victim,rerender}=proneSheet(true,'victim');
  draft.entities.push({...victim,id:'other',name:'Other'});
  rerender();
  await waitFor(()=>expect((screen.getByLabelText('Sling · ranged') as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByLabelText('Sling · ranged'));
  const modal=within(screen.getByRole('dialog',{name:'Sling'}));
  fireEvent.click(modal.getByText('Other'));
  fireEvent.click(modal.getByLabelText(/Long range/));
  fireEvent.click(modal.getByText('Scout'));
  expect((modal.getByLabelText(/Long range/) as HTMLInputElement).checked).toBe(false);
  modal.getByText('Target prone · within 6 ft?');
});

it.each([true,false])('sends a fresh crawl after a saved revision, bound = %s',async bound=>{
  const {draft,owner,victim,casting,rerender,send}=proneSheet(bound,bound?'owner':'victim');
  if(!bound){draft.active_turn_entity_id=victim.id;rerender();}
  for(const revision of [1,2]){
    if(revision===2){casting.key='new';rerender();}
    if(!bound)fireEvent.change(screen.getByLabelText('Speed (ft)'),{target:{value:'30'}});
    fireEvent.click(screen.getByText('Crawl'));
    fireEvent.change(screen.getByLabelText('Distance (ft)'),{target:{value:'5'}});
    await waitFor(()=>expect((screen.getByText('Move') as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByText('Move'));
    await waitFor(()=>expect(send).toHaveBeenCalledTimes(revision));
    const body=send.mock.calls[revision-1][0];
    expect(body.actor).toBe(bound?owner.id:victim.id);
    expect(body.form).toBe('travel');
    expect(body.facts).toEqual(bound?{feet:5}:{feet:5,speed:30});
  }
  expect(send.mock.calls[0][0].cast).not.toBe(send.mock.calls[1][0].cast);
});

it('binds target facts once and asks about provisional posture only on that target',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {owner,victim,draft}=scene();
  draft.entities.push({...victim,id:'other',name:'Other',order:3});
  const first={...card.actions[0],on_hit:hitRule};
  const second={...card.actions[0],key:'lash',title:'Whip',distances:{melee:[10]}};
  const combo={key:'pair',title:'Flurry',cost:first.cost,page:301,count:2,options:[first.key,second.key]};
  const value={...menu,actors:[{...card,actions:[first,second],combinations:[combo]}]};
  const send=vi.fn().mockResolvedValueOnce({status:'ask',request:'a',decision:{kind:'next',remaining:1,
    results:[{target:victim.id,hit:true,hp:2,posture:first.key}]}}).mockResolvedValueOnce({status:'saved'});
  const casting={send,key:'test',allowances:async()=>({
    active:true,balances:[{key:'action',left:1,label:'Action'}],rulings:[],
  })} as unknown as Casting;
  render(<CombatRosterWorkspace draft={draft} rules={{...rules,value}} casting={casting}
    renderRow={(e,p)=><tr key={e.id}><td>{e.id===owner.id&&<button onClick={event=>p.open(event.currentTarget)}>Open</button>}</td></tr>}/>);
  fireEvent.click(screen.getByText('Open'));
  await waitFor(()=>expect((screen.getByLabelText('Flurry · Sling') as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByLabelText('Flurry · Sling'));
  const modal=within(screen.getByRole('dialog',{name:'Flurry'}));
  fireEvent.click(modal.getByText('Scout'));
  fireEvent.click(modal.getByLabelText('Small'));
  fireEvent.click(modal.getByLabelText('No'));
  fireEvent.click(modal.getByText(/Enter roll/));
  await modal.findByText(/Scout · Hit · 2 HP · Prone/);
  fireEvent.click(modal.getByText('Whip'));
  fireEvent.click(modal.getByText('Other'));
  expect(modal.queryByText(/within 6 ft/)).toBeNull();
  modal.getByText('Target size');
  fireEvent.click(modal.getByText('Scout'));
  expect(modal.queryByText('Target size')).toBeNull();
  modal.getByText('Target prone · within 6 ft?');
  fireEvent.click(modal.getByLabelText('Yes'));
  fireEvent.click(modal.getByText(/Enter roll/));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(2));
  expect(send.mock.calls[1][0]).toMatchObject({target:victim.id,child:'lash',close:true,property_value:'Small',immune:false});
});
