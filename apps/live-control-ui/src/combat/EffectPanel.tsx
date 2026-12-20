import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {actorLabel,EffectAuthor,consequence,trigger,type Change} from './EffectAuthor';
import {canEndDirectly,damageCheck,editPrompt,endEffect,expiredIds,promptAction,resolvePrompt,withEffects} from './effectResolution';
import type {EffectPrompt} from './ongoingEffects';
import './EffectPanel.css';

function Decision({draft,row,change}:{draft:AnyCombatDraft;row:EffectPrompt;change:Change}) {
  const [edited,set]=useState(row);
  const [resource,choose]=useState('');
  const parent=draft.effects!.active.find(item=>item.id===row.effect_id)!;
  const action=promptAction(parent,row);
  const dirty=edited.dc!==row.dc||edited.amount!==row.amount||edited.instruction!==row.instruction;
  const amount=action==='damage'||action==='healing';
  const apply=(result:'success'|'failure'|'applied'|'skipped')=>change(()=>resolvePrompt(
    result==='skipped'?draft:editPrompt(draft,edited),row.id,
    {result,resource,value:amount?Number(edited.amount):undefined}));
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
      parent.instructions[row.instruction_index].ends_on_success&&<small>On success · {consequence(draft,parent.id)}</small>}
    {action==='save'?<><button onClick={()=>apply('success')}>Success</button>
      <button onClick={()=>apply('failure')}>Failure</button></>:<button onClick={()=>apply('applied')}>{amount?'Apply':'Done'}</button>}
    <button onClick={()=>apply('skipped')}>Skip</button>
    {dirty&&<button onClick={()=>change(()=>editPrompt(draft,edited))}>Save this occurrence</button>}
  </fieldset>;
}

export function EffectPanel({draft,source,commit,close}:{
  draft:AnyCombatDraft;source:string|null;commit:(next:AnyCombatDraft)=>boolean;close:()=>void;
}) {
  const ref=useRef<HTMLDialogElement>(null);
  const [error,warn]=useState('');
  const [ending,confirm]=useState('');
  const [damage,enter]=useState('');
  const [condition,setCondition]=useState('');
  const conditions=draft.schema==='dmb_combat_encounter_draft_v1'
    ?draft.entities.find(actor=>actor.id===source)?.conditions:undefined;
  const state=draft.effects;
  const active=state?.active??[];
  const expired=expiredIds(active);
  const shown=active.filter(row=>!source||row.source_id===source||row.target_ids.includes(source)||row.summon_ids.includes(source));
  const [adding,add]=useState(!!source&&!shown.length);
  const name=(id:string)=>actorLabel(draft,id);
  const change:Change=make=>{
    try {
      if(!commit(make())) throw new Error('Could not save. Check the encounter and try again.');
      warn('');confirm('');return true;
    } catch(e) {warn(e instanceof Error?e.message:'Check this effect.');return false;}
  };
  useEffect(()=>{
    const dialog=ref.current!;
    dialog.showModal();
    dialog.querySelector<HTMLInputElement>(".effect-name")?.focus();
    return ()=>dialog.close();
  },[]);
  return createPortal(<dialog ref={ref} className="combat-effects" aria-label="Ongoing effects"
    onCancel={e=>{e.preventDefault();close();}}>
    <header><strong>{source?name(source):'Ongoing effects'}</strong>
      <button aria-label="Close effects" onClick={close}>×</button></header>
    {error&&<div role="alert">{error}</div>}
    {draft.schema==='dmb_combat_encounter_draft_v1'&&conditions&&<details>
      <summary>Conditions{conditions.length?' · '+conditions.join(', '):''}</summary>
      {conditions.map(value=><button type="button" key={value} aria-label={'Remove condition '+value}
        onClick={()=>change(()=>({...draft,entities:draft.entities.map(actor=>actor.id===source?
          {...actor,conditions:conditions.filter(item=>item!==value)}:actor)}))}>{value} ×</button>)}
      <form onSubmit={event=>{
        event.preventDefault();
        const value=condition.trim();
        if(!value||conditions.includes(value)||conditions.length>=32) {
          warn('Use a unique condition name. Each creature can have up to 32.');
          return;
        }
        if(change(()=>({...draft,entities:draft.entities.map(actor=>actor.id===source?
          {...actor,conditions:[...conditions,value]}:actor)})))setCondition('');
      }}>
        <input aria-label="Condition name" placeholder="Condition name" maxLength={80}
          value={condition} onChange={event=>setCondition(event.target.value)}/>
        <button type="submit">Add condition</button>
      </form>
    </details>}
    {source&&(adding?<EffectAuthor draft={draft} source={source} change={change} done={()=>add(false)}/>:
      <button onClick={()=>add(true)}>+ Add effect</button>)}
    {state?.pending.filter(row=>!source||row.actor_id===source||active.some(a=>a.id===row.effect_id&&a.source_id===source))
      .map(row=><Decision key={row.id} draft={draft} row={row} change={change}/>)}
    {!!state?.review_summons.length&&<p>Review summons · {state.review_summons.map(name).join(', ')}. Creatures remain on the roster.
      <button onClick={()=>change(()=>withEffects(draft,{...state,review_summons:[]}))}>Reviewed</button></p>}
    {shown.map(item=><article key={item.id}>
      <strong>{item.name}</strong> · {name(item.source_id)} {item.concentration&&'· Concentration'}
      {expired.has(item.id)?' · Final decisions':item.rounds_left!==null&&' · '+item.rounds_left+' rounds left'}
      {!!item.target_ids.length&&<div>Affects {item.target_ids.map(name).join(', ')}</div>}
      {!!item.summon_ids.length&&<div>Summons · {item.summon_ids.map(name).join(', ')}</div>}
      {item.owner_id&&<div>Ends with {active.find(row=>row.id===item.owner_id)?.name}</div>}
      {item.notes&&<div>{item.notes}</div>}
      {!expired.has(item.id)&&item.instructions.map((step,i)=><div key={i}>Next · {trigger(step)} · {step.action} {step.amount} {step.instruction}
        {step.dc!==null&&' DC '+step.dc}{step.ends_on_success&&' · Success ends effect'}</div>)}
      {item.concentration&&!expired.has(item.id)&&source===item.source_id&&<details>
        <summary>Damage recorded elsewhere</summary>
        <input aria-label="Damage taken" type="number" min={1} value={damage} onChange={e=>enter(e.target.value)}/>
        <button onClick={()=>{if(change(()=>damageCheck(draft,source,Number(damage)))) enter('');}}>Queue check only</button>
      </details>}
      {ending===item.id?<><p>{consequence(draft,item.id)}</p>
        <button onClick={()=>change(()=>endEffect(draft,item.id))}>Confirm end</button>
        <button onClick={()=>confirm('')}>Cancel</button></>:<button onClick={()=>canEndDirectly(draft,item)
          ?change(()=>endEffect(draft,item.id)):confirm(item.id)}>End {item.name}</button>}
    </article>)}
    {!!state?.recent.length&&<details><summary>Recent decisions</summary>{state.recent.map(row=>
      <div key={row.id}>{row.actor_name} · {row.effect_name} · {row.instruction} · {row.result} {row.value}</div>)}</details>}
  </dialog>,document.body);
}
