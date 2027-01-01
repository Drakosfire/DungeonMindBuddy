import {EquipmentHint} from "./DerivedArmor";
import {useState} from 'react';
import type {AnyCombatDraft} from './ManualCombatTypes';
import type {Change} from './EffectAuthor';
import type {EffectPrompt,OngoingEffect} from './ongoingEffects';
import {endEffect, resolvePrompt} from './effectResolution';

export type Settle=(body:object)=>Promise<unknown>;
type Answer={request:string;value:unknown};
type Reply={status:'ask';request:string;decision:{kind:string;count:number;sides:number;dc?:number}}
  | {status:'proposal';ended:string[];life:{hp:number;temporary:number;dead:boolean;incapacitated:boolean;prone:boolean}};

export function LaterRoll({draft,row,due,settle,change}:{
  draft:AnyCombatDraft;row:EffectPrompt;due:NonNullable<OngoingEffect['delayed']>;settle:Settle;change:Change
}){
  const [monster,setMonster]=useState(draft.schema!=='dmb_combat_encounter_draft_v2'&&draft.entities.find(a=>a.id===row.actor_id)?.team==='enemy');
  const [defense,setDefense]=useState('normal');
  const [bonus,setBonus]=useState('');
  const [faces,setFaces]=useState('');
  const [answers,setAnswers]=useState<Answer[]>([]);
  const [reply,show]=useState<Reply>();
  const [error,warn]=useState('');
  const [busy,lock]=useState(false);
  const focus=draft.effects?.active.some(e=>e.concentration&&e.source_id===row.actor_id);
  async function send(value?:unknown){
    if(busy)return;
    lock(true);warn('');
    try{
      const next=reply?.status==='ask'?[...answers,{request:reply.request,value}]:[];
      const r=await settle({settle:row.id,scope:monster?'monster':'character',defense,
        save:focus?Number(bonus):null,answers:next}) as Reply;
      if(r.status==='proposal'){
        change(()=>{
          let updated=resolvePrompt(draft,row.id,{result:'applied'});
          for(const id of r.ended)updated=endEffect(updated,id);
          if(updated.schema==='dmb_combat_encounter_draft_v2')throw Error('Check encounter type.');
          const life=r.life;
          return {...updated,entities:updated.entities.map(a=>a.id!==row.actor_id?a:{
            ...a,hp:life.hp,temp_hp:life.temporary,defeated:life.dead,
            conditions:[...a.conditions,...(life.incapacitated?['Unconscious']:[]),...(life.prone?['Prone']:[])],
          })};
        });
      }else if(r.status==='ask'){
        show(r);setAnswers(next);setFaces('');
      }else throw Error('Check the roll and current defenses.');
    }catch(e){warn(e instanceof Error?e.message:'Check this roll.');}
    finally{lock(false);}
  }
  const q=reply?.status==='ask'?reply.decision:null;
  const save=q?.kind==='concentration';
  const count=save?1:q?.count,sides=save?20:q?.sides;
  const dice=faces.trim().split(/[,\s]+/).map(Number);
  return <>
    {!q?<><p>{due.count}d{due.sides} {due.damage_type} · Check current modifiers</p>
      <fieldset disabled={busy}>
        {['normal','resistance','immunity','vulnerability'].map(d=><label key={d}><input type="radio" checked={defense===d} onChange={()=>setDefense(d)}/>{d}</label>)}
        <label><input type="checkbox" checked={monster} onChange={e=>setMonster(e.target.checked)}/> Monster</label>
        {focus&&<EquipmentHint actor={row.actor_id}/>}
        {focus&&<label>Constitution save bonus <input type="number" value={bonus} onChange={e=>setBonus(e.target.value)}/></label>}
        <button disabled={focus&&!bonus} onClick={()=>void send()}>Roll damage →</button>
      </fieldset></>:q.kind==='later_critical_dice'?<>
        <p>Does the critical hit double these later dice?</p>
        <button disabled={busy} onClick={()=>void send(false)}>Normal dice</button>
        <button disabled={busy} onClick={()=>void send(true)}>Double dice</button>
      </>:<>
        <label>{save?'Concentration save':'Damage'} · {count}d{sides} <input value={faces} placeholder="Die results, separated by spaces" onChange={e=>setFaces(e.target.value)}/></label>
        <button disabled={busy||dice.length!==count||!sides||dice.some(d=>!Number.isInteger(d)||d<1||d>sides)}
          onClick={()=>void send(save?{d20:dice,dice:{}}:dice)}>{save?'Resolve save':'Apply damage'}</button>
      </>}
    {q&&<button disabled={busy} onClick={()=>{show(undefined);warn('');}}>Start over</button>}
    {error&&<p role="alert">{error}</p>}
  </>;
}
