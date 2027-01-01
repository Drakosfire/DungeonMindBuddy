import {EquipmentHint} from "./DerivedArmor";
import {useState} from 'react';
import {Roll,type Decision} from './AttackCast';
import type {Settle} from './LaterRoll';
import type {EffectPrompt,OngoingEffect} from './ongoingEffects';
import type {AnyCombatDraft} from './ManualCombatTypes';

type Retry=NonNullable<NonNullable<OngoingEffect['roll_grant']>['retry']>;
type Response={status:'ask';decision:Decision;request:string}|
  {status:'resolved';boundary:{decision:string};outcome:'release_recipient'|'retain'};

export function RecipientSave({draft,row,settle,retry,apply}:{
  draft:AnyCombatDraft;row:EffectPrompt;settle?:Settle;retry:Retry;apply:(v:'success'|'failure')=>unknown
}){
  const [bonus,setBonus]=useState(String(retry.bonuses[row.actor_id]));
  const [ask,setAsk]=useState<Extract<Response,{status:'ask'}>>();
  const [busy,lock]=useState(false);
  const [error,warn]=useState('');
  async function send(value?:unknown){
    if(!settle||busy)return;
    lock(true);warn('');
    try{
      const r=await settle({settle:row.id,scope:'character',defense:'normal',save:Number(bonus),
        answers:ask?[{request:ask.request,value}]:[]}) as Response;
      if(r.status==='ask')setAsk(r);
      else if(r.status==='resolved'&&r.boundary.decision===row.id)apply(r.outcome==='release_recipient'?'success':'failure');
      else throw new Error('Refresh this turn before rolling.');
    }catch(e){setAsk(undefined);warn(String(e))}finally{lock(false)}
  }
  return <fieldset disabled={busy}>
    <legend>{retry.condition} · {retry.ability} DC {retry.dc}</legend>
    <small>Success releases this creature. Failure keeps the effect until the next check.</small>
    {settle&&draft.schema==='dmb_combat_encounter_draft_v1'&&(ask?
      <Roll q={ask.decision} name={retry.ability} draft={draft} next={v=>void send(v)}/>:
      <><EquipmentHint actor={row.actor_id}/><label>Save bonus <input type="number" min="-100" max="100" value={bonus} onChange={e=>setBonus(e.target.value)}/></label>
      <button disabled={!bonus||!Number.isInteger(Number(bonus))||Math.abs(Number(bonus))>100} onClick={()=>void send()}>Roll save</button></>)}
    {error&&<p role="alert">{error}</p>}
    <details open={!settle}><summary>Rolled at table</summary>
      <button onClick={()=>apply('success')}>Success</button>
      <button onClick={()=>apply('failure')}>Failure</button>
    </details>
  </fieldset>
}
