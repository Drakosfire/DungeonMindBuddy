import { useRef, useState } from 'react';
import type { Casting } from './AttackCast';
import type { CombatEncounterDraft, CombatEntity } from './combatTypes';
import type { Creature, OnHit, Roster } from './ruleRoster';
import type { Use } from '../players/StandardActions';

export function posture(draft:CombatEncounterDraft,id:string,roster?:Roster){
  const source=draft.effects?.active.find(e=>e.standard?.origin_action&&e.target_ids.includes(id))?.standard?.origin_action;
  return postureRule(source,roster);
}

export function postureRule(source?:string,roster?:Roster){
  if(!source)return;
  for(const actor of roster?.actors??[]){
    const rule=actor.actions.find(action=>action.key===source)?.on_hit;
    if(rule)return rule;
  }
}

export function hitSummary({grant,when}:OnHit){
  const upper=when.accept[when.accept.length-1];
  return grant.label+' on hit · '+(when.property==='size'?upper+' or smaller':when.accept.join(' / '));
}

function Binary({name,question,yes,no}:{name:string;question:string;yes:string;no:string}){
  return <div className="hit-facts" role="group" aria-label={question}>
    <span>{question}</span>
    <label><input required type="radio" name={name} value="yes"/>{yes}</label>
    <label><input required type="radio" name={name} value="no"/>{no}</label>
  </div>;
}

export function HitFacts({rule,subject,bound,near,askNear}:{
  rule?:OnHit;subject?:Creature['subject'];bound:boolean;near?:number;askNear:boolean;
}){
  return <>
    {rule&&subject&&<small>{subject.properties[rule.when.property].join(' or ')}
      {subject.immunities[rule.grant.label]?' · Immune to '+rule.grant.label:''}</small>}
    {rule&&!bound&&<>
      <div className="hit-facts" role="group" aria-label={'Target '+rule.when.property}>
        <span>Target {rule.when.property}</span>
        {rule.when.domain.map(value=><label key={value}><input required type="radio" name="property" value={value}/>{value}</label>)}
      </div>
      <Binary name="immune" question={'Immune to '+rule.grant.label+'?'} yes="Yes" no="No"/>
    </>}
    {askNear&&<Binary name="close" question={'Target prone · within '+near+' ft?'} yes="Yes" no="No"/>}
  </>;
}

export function PostureActions({draft,actor,casting,rule,speed,waiting}:{
  draft:CombatEncounterDraft;actor:CombatEntity;casting:Casting;rule?:OnHit;speed?:number;waiting:boolean;
}){
  const [busy,setBusy]=useState(false);
  const [error,warn]=useState('');
  const [observed,observe]=useState('');
  const previous=useRef<Use | undefined>(undefined);
  const lock=useRef(false);
  if(!rule)return null;
  const active=actor.id===draft.active_turn_entity_id;
  async function send(form:string,feet?:number){
    if(lock.current)return;
    lock.current=true;setBusy(true);warn('');
    const facts={...(feet===undefined?{}:{feet}),...(speed===undefined?{speed:Number(observed)}:{})};
    if(previous.current?.form!==form||previous.current.facts.feet!==feet||previous.current.facts.speed!==facts.speed){
      previous.current={actor:actor.id,form,facts,cast:crypto.randomUUID()};
    }
    try{
      const result=await casting.send(previous.current);
      if(result.status!=='saved')throw Error('Check the remaining movement.');
    }catch(e){
      warn(e instanceof Error?e.message:'Check the turn and try again.');
    }finally{
      lock.current=false;setBusy(false);
    }
  }
  return <div className="posture-actions">
    <b>{rule.grant.label}</b>
    {active&&<>
      {speed===undefined&&<label>Speed (ft) <input type="number" min={1} value={observed}
        disabled={busy} onChange={e=>observe(e.target.value)}/></label>}
      <button type="button" className="item-verb" onClick={()=>void send('posture')} disabled={waiting||busy||(speed===undefined&&!(Number(observed)>0))}>
        Stand up
      </button>
      <details><summary>Crawl</summary>
        <form onSubmit={e=>{e.preventDefault();void send('travel',Number(new FormData(e.currentTarget).get('feet')));}}>
          <label>Distance (ft) <input type="number" min={1} required name="feet"/></label>
          <button type="submit" className="item-verb" disabled={waiting||busy||(speed===undefined&&!(Number(observed)>0))}>Move</button>
          <small>Each foot costs {1+rule.grant.crawl} ft of movement.</small>
        </form>
      </details>
    </>}
    {error&&<small role="alert">{error}</small>}
  </div>;
}
