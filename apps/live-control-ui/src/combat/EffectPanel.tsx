import {RecipientSave} from './RecipientSave';
import {SightCheck} from './SightCheck';
import {remainingRounds} from './ongoingEffects';
import {LaterRoll,type Settle} from './LaterRoll';
import {removeParticipant} from './companions';
import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {actorLabel,EffectAuthor,consequence,trigger,type Change} from './EffectAuthor';
import {damageCheck,editPrompt,endEffect,expiredIds,recoveryBlocked,promptAction,resolvePrompt,withEffects} from './effectResolution';
import type {EffectPrompt} from './ongoingEffects';
import './EffectPanel.css';

function Decision({draft,row,change,advancing,settle}:{settle?:Settle;advancing?:boolean;draft:AnyCombatDraft;row:EffectPrompt;change:Change}) {
  const [edited,set]=useState(row);
  const [resource,choose]=useState('');
  const parent=draft.effects!.active.find(item=>item.id===row.effect_id)!;
  const action=promptAction(parent,row);
  const dirty=edited.dc!==row.dc||edited.amount!==row.amount||edited.instruction!==row.instruction;
  const amount=action==='damage'||action==='healing';
  const apply=(result:'success'|'failure'|'applied'|'skipped')=>change(()=>resolvePrompt(
    result==='skipped'?draft:editPrompt(draft,edited),row.id,
    {result,resource,value:amount?Number(edited.amount):undefined}));
  if(parent.roll_grant?.retry&&row.instruction_index!==null){
    return <fieldset><legend>{actorLabel(draft,row.actor_id)} · {parent.name}</legend>
      <RecipientSave {...{draft,row,settle}} retry={parent.roll_grant.retry} apply={apply}/>
    </fieldset>
  }
  if(parent.delayed){
    const d=parent.delayed;
    return <fieldset><legend>{actorLabel(draft,row.actor_id)} · {parent.name}</legend>
      {settle&&<LaterRoll {...{draft,row,change,settle}} due={d}/>}
      <details open={!settle}><summary>Resolve at table</summary>
      <p>Resolve {d.count}d{d.sides} {d.damage_type} damage at the table.
        {d.critical?' Decide whether the critical hit doubles these dice.':''} Update HP and concentration manually.</p>
      <button onClick={()=>apply('applied')}>Resolved at table</button></details>
    </fieldset>;
  }
  return <fieldset>
    <legend>{actorLabel(draft,row.actor_id)} · {parent.name} · {action}</legend>
    {row.damage!==null&&<strong>{row.damage} damage</strong>}
    <input aria-label="This instruction" value={edited.instruction} maxLength={160}
      onChange={e=>set({...edited,instruction:e.target.value})}/>
    {amount&&<>
      <label>Amount <input maxLength={40} value={edited.amount}
        onChange={e=>set({...edited,amount:e.target.value})}/></label>
      {draft.schema==='dmb_combat_encounter_draft_v2'&&<select aria-label="Resource" value={resource}
        onChange={e=>choose(e.target.value)}><option value="">Select resource</option>
        {Object.keys(draft.entities.find(a=>a.id===row.actor_id)!.values.resources).map(key=>
          <option key={key}>{key}</option>)}</select>}
      {edited.amount&&!Number.isInteger(Number(edited.amount))&&<small>Roll at the table and enter the total.</small>}
    </>}
    {action==='save'&&<label>DC <input type="number" min={0} max={9999} placeholder="GM" value={edited.dc??''}
      onChange={e=>set({...edited,dc:e.target.value?Number(e.target.value):null})}/></label>}
    {row.instruction_index===null?<small>On failure · {consequence(draft,parent.id)}</small>:
      parent.instructions[row.instruction_index].ends_on_success&&<small>On success · {parent.stages||(parent.instructions[row.instruction_index].ends_on_success==='recipient'&&parent.target_ids.length>1)
        ?'Ends for this entity only':consequence(draft,parent.id)}</small>}
    {action==='healing'&&recoveryBlocked(draft,row.actor_id)
      ?<small>HP recovery is blocked for this creature. Skip this occurrence.</small>
      :action==='save'?<><button onClick={()=>apply('success')}>Success</button>
      <button onClick={()=>apply('failure')}>Failure</button></>:<button onClick={()=>apply('applied')}>{amount?'Apply':'Done'}</button>}
    {parent.stages?<small>{parent.stages.phase==="first"?"Failure → "+parent.stages.initial:"Failure → "+parent.stages.final}</small>:advancing?<details><summary>Skip</summary>
      <button onClick={()=>apply('skipped')}>Skip this check</button>
    </details>:<button onClick={()=>apply('skipped')}>Skip</button>}
    {dirty&&<button onClick={()=>change(()=>editPrompt(draft,edited))}>Save this occurrence</button>}
  </fieldset>;
}

export function EffectPanel({draft,source,commit,close,editor,turn,advancing,savedHistory,settle}:{settle?:Settle;
  savedHistory?:React.ReactNode;
  turn?:boolean;advancing?:boolean;
  editor?:{condition?:string};
  draft:AnyCombatDraft;source:string|null;commit:(next:AnyCombatDraft)=>boolean;close:()=>void;
}) {
  const ref=useRef<HTMLDialogElement>(null);
  const [error,warn]=useState('');
  const [damage,enter]=useState('');
  const state=draft.effects;
  const active=state?.active??[];
  const expired=expiredIds(active);
  const shown=active.filter(row=>!source||row.source_id===source||row.target_ids.includes(source)||row.summon_ids.includes(source));
  const [adding,add]=useState(!!editor||!!source&&!shown.length);
  const name=(id:string)=>actorLabel(draft,id);
  const change:Change=make=>{
    try {
      if(!commit(make())) throw new Error('Could not save. Check the encounter and try again.');
      warn('');return true;
    } catch(e) {warn(e instanceof Error?e.message:'Check this effect.');return false;}
  };
  useEffect(()=>{
    const dialog=ref.current!;
    dialog.showModal();
    dialog.querySelector<HTMLInputElement>(".effect-name")?.focus();
    return ()=>dialog.close();
  },[]);
  return createPortal(<dialog ref={ref} className="combat-effects" aria-label={advancing?'Resolve before advancing':'Ongoing effects'}
    onCancel={e=>{e.preventDefault();close();}}>
    <header><strong>{turn?'Resolve before advancing':source?name(source):'Ongoing effects'}</strong>
      <button aria-label="Close effects" onClick={close}>×</button></header>
    {error&&<div role="alert">{error}</div>}
    {source&&adding&&<EffectAuthor draft={draft} source={source} condition={editor?.condition}
      change={change} done={editor?close:()=>add(false)}/>}
    {source&&!adding&&draft.schema!=='dmb_combat_encounter_draft_v1'&&<button onClick={()=>add(true)}>+ Add effect</button>}
    {!editor&&<>
    {advancing&&<small role="status">{state?.pending.length} due · Advances automatically after the last check</small>}
    {state?.pending.filter(row=>!source||row.actor_id===source||active.some(a=>a.id===row.effect_id&&a.source_id===source))
      .slice(0,advancing?1:undefined).map(row=><Decision settle={settle} advancing={advancing} key={row.id} draft={draft} row={row} change={change}/>)}
    {!turn&&<>
    {!!state?.review_summons.length&&<p>Review summons · {state.review_summons.map(name).join(', ')}. Creatures remain on the roster.
      {draft.schema==='dmb_combat_encounter_draft_v1'&&state.review_summons.map(id=>
        <button key={id} onClick={()=>change(()=>removeParticipant(draft,id))}>Dismiss {name(id)}</button>)}
      <button onClick={()=>change(()=>withEffects(draft,{...state,review_summons:[]}))}>Reviewed</button></p>}
    {shown.map(item=><article key={item.id}>
      <strong>{item.name}</strong> · {name(item.source_id)} {item.concentration&&'· Concentration'}
      {expired.has(item.id)?' · Final decisions':item.rounds_left!==null&&' · '+item.rounds_left+' rounds left'}
      {!!item.target_ids.length&&<div>Affects {item.target_ids.map(name).join(', ')}</div>}
      {!!item.summon_ids.length&&<div>Summons · {item.summon_ids.map(name).join(', ')}</div>}
      {item.owner_id&&<div>Ends with {active.find(row=>row.id===item.owner_id)?.name}</div>}
      {item.next_attack&&<div>
        {item.next_attack.role==='defender'
          ? 'The next attack against '+name(item.target_ids[0])+' has advantage.'
          : name(item.target_ids[0])+' has disadvantage on their next attack.'}
        {' '}Expires at the end of {name(item.next_attack.until==='end_of_casters_next_turn'?item.source_id:item.target_ids[0])}’s {item.next_attack.turn_started?'current':'next'} turn.
        {' '}If you roll outside Combat, clear this after the roll, hit or miss.
      </div>}
      {item.terrain&&<div>Ground in the cylinder costs {item.terrain.extra_foot_per_foot} extra ft per foot until the end of {name(item.source_id)}’s {item.terrain.source_turn_started?'current':'next'} turn.</div>}
      {item.condition&&<div>{item.condition.name} until the end of {name(item.source_id)}’s {item.condition.source_turn_started?'current':'next'} turn.</div>}
      {item.prevention&&<div>{item.prevention.operation==='regain_hp'
        ? 'Cannot regain HP until the end of '+name(item.source_id)+'’s '+(item.prevention.source_turn_started?'current':'next')+' turn.'
        : 'No Opportunity Attacks until the start of '+name(item.target_ids[0])+'’s next turn. Other reactions are unaffected.'}</div>}
      {item.roll_grant&&<div>{item.roll_grant.retry?item.roll_grant.retry.condition+' · '+item.roll_grant.retry.ability+' save at turn end':'Attacks and saving throws'} · {remainingRounds(item.roll_grant.remaining_cycles)} at {name(item.source_id)}’s initiative.</div>}
      {item.sense&&<div>Sight · {item.sense.feet} ft · {remainingRounds(item.sense.remaining_cycles)} at {name(item.source_id)}’s initiative.</div>}
      {item.speed?.expires==='elapsed'&&<div>Speed and special speeds +{item.speed.feet} ft · {remainingRounds(item.speed.remaining_cycles)} at {name(item.source_id)}’s initiative. Copies of this spell don’t stack.</div>}
      {item.speed?.expires==='source_next_start'&&<div>Speed and special speeds −{item.speed.feet} ft until the start of {name(item.source_id)}’s next turn. Apply only the strongest instance of this spell.</div>}
      {item.notes&&<div>{item.notes}</div>}
      {item.stages&&<button type="button" onClick={()=>change(()=>endEffect(draft,item.id))}>Wake {name(item.target_ids[0])}</button>}
      {!expired.has(item.id)&&(!item.stages||item.stages.phase==='repeat')&&item.instructions.map((step,i)=><div key={i}>Next · {trigger(step)} · {step.action} {step.amount} {step.instruction}
        {step.dc!==null&&' DC '+step.dc}{item.stages||step.ends_on_success==='recipient'?' · Success ends for this entity':step.ends_on_success&&' · Success ends entire effect'}</div>)}
      {item.concentration&&!expired.has(item.id)&&source===item.source_id&&<details>
        <summary>Damage recorded elsewhere</summary>
        <input aria-label="Damage taken" type="number" min={1} value={damage} onChange={e=>enter(e.target.value)}/>
        <button onClick={()=>{if(change(()=>damageCheck(draft,source,Number(damage)))) enter('');}}>Queue check only</button>
      </details>}
      {(item.summon_ids.length>0||active.some(child=>child.owner_id===item.id))&&<div><small>{consequence(draft,item.id)}</small></div>}
      <button type="button" onClick={()=>change(()=>endEffect(draft,item.id))}>End {item.name}{item.speed?.expires==='elapsed'&&item.target_ids.length>1?' for everyone':''}</button>
    </article>)}
    {settle&&[...new Set(shown.filter(e=>e.sense).map(e=>e.target_ids[0]))].map(id=>
      <SightCheck key={id} active={active} recipient={id} name={name(id)} settle={settle}/>)}
    {!source&&savedHistory}
    {!!state?.recent.length&&<details><summary>Recent decisions</summary>{state.recent.map(row=>
      <div key={row.id}>{row.actor_name} · {row.effect_name} · {row.instruction} · {row.result} {row.value}</div>)}</details>}
    </>}
    </>}
  </dialog>,document.body);
}
