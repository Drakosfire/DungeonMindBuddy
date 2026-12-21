import type {OngoingEffect} from './ongoingEffects';
import {expiredIds} from './effectResolution';
import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {CombatPicker, creature} from './CombatPicker';
import type {CombatEntity} from './combatTypes';

type Mode=NonNullable<CombatEntity['companion']>['initiative'];
export interface CompanionControls {
  roster: CombatEntity[];
  effects:OngoingEffect[];
  activeGroup:boolean;
  add:(rows:CombatEntity[],effect?:string)=>string|void;
  replace:(row:CombatEntity)=>boolean;
  collapsed:boolean;
  toggle:()=>void;
  hidden:boolean;
}

export function CompanionDialog({actor,controls,worldId,close}:{
  actor:CombatEntity;controls:CompanionControls;worldId:string;close:()=>void;
}){
  const ref=useRef<HTMLDialogElement>(null);
  const [mode,setMode]=useState<Mode>(actor.companion?.initiative??'after');
  const [tab,select]=useState('Quick create');
  const [error,warn]=useState('');
  const {roster}=controls;
  const controller=roster.find(row=>row.id===actor.companion?.controller_id);
  const available=roster.filter(row=>row!==actor&&!row.companion&&!roster.some(c=>c.companion?.controller_id===row.id));
  const [effect,link]=useState('');
  const expired=expiredIds(controls.effects);
  const options=controls.effects.filter(item=>item.source_id===actor.id&&!expired.has(item.id));
  const slots=100-roster.length;
  useEffect(()=>{
    const dialog=ref.current!;
    dialog.showModal();
    dialog.querySelector<HTMLInputElement>('input[name=name]')?.focus();
    return ()=>dialog.close();
  },[]);
  function add(rows:CombatEntity[]){
    const refusal=controls.add(rows.map(row=>({...row,team:actor.team==='pc'?'ally' as const:actor.team,
      companion:{controller_id:actor.id,initiative:mode}})),effect);
    if(refusal)return refusal;
    close();
  }
  function replace(row:CombatEntity){
    if(controls.replace(row))close();
    else warn('Could not save that change. Check the encounter.');
  }
  const title=controller?'Manage '+actor.name:'Add companion to '+actor.name;
  return createPortal(<dialog ref={ref} aria-label={title} className="combat-effects companion-dialog"
    onCancel={e=>{e.preventDefault();close();}}>
    <header><strong>{title}</strong><button aria-label="Close companions" onClick={close}>×</button></header>
    <label>Turn <select value={mode} onChange={e=>setMode(e.target.value as Mode)}>
      <option value="after">After {controller?.name??actor.name}</option>
      <option value="independent">Independent initiative</option>
    </select></label>
    {controller?<p>
      <button onClick={()=>replace({...actor,companion:{controller_id:controller.id,initiative:mode}})}>Save turn</button>{' '}
      <button onClick={()=>{const row={...actor};delete row.companion;replace(row);}}>Detach from {controller.name}</button>
    </p>:<>
      {!!options.length&&tab!=='Attach existing'&&<details>
        <summary>Summon duration{effect?' · linked':''}</summary>
        <label>Review when <select value={effect} onChange={e=>link(e.target.value)}>
          <option value="">No linked effect</option>
          {options.map(item=><option key={item.id} value={item.id}>{item.name} ends</option>)}
        </select></label>
      </details>}
      <nav>{['Quick create','Find creature','Attach existing'].map(t=>
        <button key={t} aria-pressed={tab===t} onClick={()=>{select(t);warn('');}}>{t}</button>)}</nav>
      {tab==='Quick create'&&<form onSubmit={e=>{
        e.preventDefault();
        const values=new FormData(e.currentTarget);
        const number=(key:string)=>values.get(key)?Number(values.get(key)):null;
        const name=String(values.get('name')).trim();
        if(!name)return warn('Enter a name.');
        try{
          const rows=creature({key:'custom',name,detail:''},null,Number(values.get('count')));
          warn(add(rows.map(row=>({...row,hp:number('hp'),max_hp:number('hp'),ac:number('ac')})))||'');
        }catch(err){warn(String(err));}
      }}>
        <input name="name" aria-label="Companion name" placeholder="Name" maxLength={160} required/>
        <label>Quantity <input name="count" type="number" min={1} max={Math.min(20,slots)} defaultValue={1} required/></label>
        <label>AC <input name="ac" type="number" min={-999999} max={999999}/></label>
        <label>HP <input name="hp" type="number" min={0} max={999999}/></label>
        <button type="submit" disabled={!slots}>{slots?'Add':'Roster full'}</button>
      </form>}
      {tab==='Find creature'&&<CombatPicker companions worldId={worldId} entities={roster} disabled={false} remainingSlots={slots} onAdd={add}/>}
      {tab==='Attach existing'&&<div>{available.length?available.map(row=>
        <button key={row.id} onClick={()=>replace({...row,companion:{controller_id:actor.id,initiative:mode}})}>
          {row.name} · {row.team} · HP {row.hp??'—'}
        </button>):<p>No available combatants to attach.</p>}</div>}
    </>}
    {error&&<p role="alert">{error}</p>}
  </dialog>,document.body);
}
