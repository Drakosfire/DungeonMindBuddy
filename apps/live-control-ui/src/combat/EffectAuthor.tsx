import {useState} from 'react';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {applyTimed,preview,reviewRows,type Outcome} from './effectCorrection';
import {expiredIds} from './effectResolution';
import {planEffectEnd,type EffectInstruction,type OngoingEffect} from './ongoingEffects';

export type Change = (make:()=>AnyCombatDraft)=>boolean;

export function actorLabel(draft:AnyCombatDraft,id:string) {
  const index=draft.entities.findIndex(a=>a.id===id);
  const name=draft.entities[index]?.name;
  return draft.entities.some((a,i)=>i!==index&&a.name===name)?name+' · #'+(index+1):name;
}

export function consequence(draft:AnyCombatDraft,id:string) {
  const plan=planEffectEnd(draft.effects!.active,id);
  const names=(ids:string[])=>ids.map(key=>actorLabel(draft,key)).join(', ');
  const targets=[...new Set(plan.ended.flatMap(row=>row.target_ids))];
  return 'Ends '+plan.ended.map(row=>row.name).join(', ')+'. '+
    (targets.length?'Releases '+names(targets)+'. ':'')+
    (plan.reviewSummons.length?'Review summons · '+names(plan.reviewSummons):'');
}

const timings={target:'Each affected turn',source:'Source turn',each:'Every turn',round:'Once per round'};
export function trigger(step:EffectInstruction) {
  return step.timing==='round'?'Round close':timings[step.whose]+' · '+step.timing;
}

const blank:EffectInstruction={action:'damage',timing:'start',whose:'target',amount:'',
  dc:null,ends_on_success:false,instruction:''};

function Instruction({step,set,remove}:{step:EffectInstruction;set:(step:EffectInstruction)=>void;remove:()=>void}) {
  const patch=(value:Partial<EffectInstruction>)=>set({...step,...value});
  return <fieldset>
    <select aria-label="Action" value={step.action} onChange={e=>patch({
      action:e.target.value as EffectInstruction['action'],ends_on_success:e.target.value==='save'?'recipient':false,dc:null,amount:''})}>
      <option value="damage">Damage</option><option value="healing">Healing</option>
      <option value="save">Check or save</option><option value="reminder">Reminder</option>
    </select>
    <select aria-label="Trigger" value={step.whose} onChange={e=>{
      const whose=e.target.value as EffectInstruction['whose'];
      patch({whose,timing:whose==='round'?'round':step.timing==='round'?'start':step.timing});
    }}>{Object.entries(timings).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select>
    {step.whose!=='round'&&<select aria-label="When" value={step.timing}
      onChange={e=>patch({timing:e.target.value as 'start'|'end'})}><option value="start">Start</option><option value="end">End</option></select>}
    <input aria-label="Instruction" placeholder="Instruction" maxLength={160} value={step.instruction}
      onChange={e=>patch({instruction:e.target.value})}/>
    {step.action==='save'?<>
      <input type="number" aria-label="DC" placeholder="DC" min={0} max={9999} value={step.dc??''}
        onChange={e=>patch({dc:e.target.value?Number(e.target.value):null})}/>
      <label><input type="checkbox" checked={!!step.ends_on_success}
        onChange={e=>patch({ends_on_success:e.target.checked?'recipient':false})}/>
        {step.ends_on_success===true?'Success ends entire effect':'Success ends for this entity'}</label>
      {!!step.ends_on_success&&<details open={step.ends_on_success===true||undefined}>
        <summary>Save options</summary>
        <label><input type="checkbox" checked={step.ends_on_success===true}
          onChange={e=>patch({ends_on_success:e.target.checked?true:'recipient'})}/>End for everyone on success</label>
      </details>}
    </>:step.action!=='reminder'&&<input aria-label="Amount or dice" placeholder="6 or 2d6" maxLength={40}
      value={step.amount} onChange={e=>patch({amount:e.target.value})}/>}
    <button type="button" onClick={remove}>Remove step</button>
  </fieldset>;
}

function CreaturePicker({draft,ids,set,summons=false}:{
  draft:AnyCombatDraft;ids:string[];set:(ids:string[])=>void;summons?:boolean;
}) {
  const [open,show]=useState(false);
  const [query,search]=useState('');
  const noun=summons?'summons':'targets';
  const remove=(id:string)=>set(ids.filter(key=>key!==id));
  const matches=open?draft.entities.filter(actor=>actorLabel(draft,actor.id).toLowerCase().includes(query.trim().toLowerCase())):[];
  return <div className="effect-picker">
    <button type="button" aria-expanded={open} onClick={()=>{show(!open);search('');}}>
      {open?'Done with '+noun:ids.length?'Edit '+noun:'+ Add '+noun}
    </button>
    {ids.map(id=><button type="button" key={id} className="effect-tag"
      aria-label={'Remove '+actorLabel(draft,id)+' from '+noun} onClick={()=>remove(id)}>
      {actorLabel(draft,id)} ×
    </button>)}
    {open&&<div className="effect-options">
      <input type="search" autoFocus aria-label={'Search '+noun} placeholder="Find a combatant"
        value={query} onChange={e=>search(e.target.value)}
        onKeyDown={e=>{if(e.key==='Enter')e.preventDefault();}}/>
      <div role="group" aria-label={summons?'Linked summons':'Targets'}>
        {matches.map(actor=><label key={actor.id}>
          <input type="checkbox" checked={ids.includes(actor.id)}
            onChange={e=>e.target.checked?set([...ids,actor.id]):remove(actor.id)}/>
          {actorLabel(draft,actor.id)}
        </label>)}
        {!matches.length&&<small role="status">No matching combatants</small>}
      </div>
    </div>}
  </div>;
}

export function EffectAuthor({draft,source,change,done,condition}:{condition?:string;draft:AnyCombatDraft;source:string;change:Change;done:()=>void}) {
  const [item,set]=useState<Omit<OngoingEffect,'target_ids'>>(()=>({id:crypto.randomUUID(),source_id:source,name:condition??'',notes:'',
    summon_ids:[],concentration:false,owner_id:null,rounds_left:null,instructions:[]}));
  const patch=(partial:Partial<typeof item>)=>{
    answer({});setAssume(false);set({...item,...partial});
  };
  const active=draft.effects?.active??[];
  const prior=item.concentration&&active.find(row=>row.source_id===item.source_id&&row.concentration);
  const blocked=expiredIds(active);
  if(prior) planEffectEnd(active,prior.id).ended.forEach(row=>blocked.add(row.id));
  const standard=draft.schema==='dmb_combat_encounter_draft_v1';
  // An explicit empty selection must stay empty. Only default while a step exists.
  const [pickedTargets,pickTargets]=useState<string[]>();
  const targets=pickedTargets??(item.instructions.length||item.source_id!==source?[source]:[]);
  const [startId,setStart]=useState('');
  const [immediate,setImmediate]=useState(false);
  const [assume,setAssume]=useState(false);
  const [answers,answer]=useState<Record<string,Outcome>>({});
  const ticks=draft.effects?.history?.ticks??[];
  const began=startId?ticks.findIndex(t=>t.id===startId):null;
  const history=preview(draft,{...item,target_ids:targets},began);
  const latest=draft.schema==='dmb_combat_encounter_draft_v1'?draft.active_turn_entity_id:draft.turn.active_actor_id;
  const starts=ticks.flatMap((t,i)=>t.kind==='turn.start'?[i]:[]).reverse();
  const position=(i:number)=>{
    const t=ticks[i];
    return t?(t.number===null?'':'R'+t.number+' · ')+(t.actor?actorLabel(draft,t.actor)??'Removed actor':'Round close')+' · #'+(i+1):'Unknown';
  };
  const {relevant,ended}=reviewRows(history.rows,{...item,target_ids:targets},assume?{}:answers);
  const historical=relevant.filter(r=>!r.current);
  const timing=<div className="effect-timing">
    <label>Source <select aria-label="Effect source" value={item.source_id} onChange={e=>patch({source_id:e.target.value})}>
      {draft.entities.map(a=><option key={a.id} value={a.id}>{actorLabel(draft,a.id)}</option>)}
    </select></label>
    {began===null&&item.instructions.map((step,i)=>{
      const own=step.whose==='each'||(step.whose==='source'?latest===item.source_id:!!latest&&targets.includes(latest));
      const expires=item.rounds_left===1 && step.timing==='start' && latest && own &&
        step.whose!=='each' && (step.whose==='source'||targets.length===1) &&
        (draft.schema==='dmb_combat_encounter_draft_v1'||draft.turn.kind==='ordered_rounds');
      return <small key={i}>First {step.action} · {immediate?'Now':expires?'Expires before next start':step.timing==='round'?'Round close':
        step.timing==='end'&&latest&&own?'End of this turn':(step.timing==='start'?'Start':'End')+' of next matching turn'}</small>;
    })}
    {history.remaining!==null&&!history.expired&&!ended&&<small>Expires after {history.remaining} round {history.remaining===1?"close":"closes"}, including this round.</small>}
    {began===null&&item.instructions.length>0&&<label><input type="checkbox" checked={immediate}
      onChange={e=>setImmediate(e.target.checked)}/> Also check immediately</label>}
    <details><summary>{began===null?'Began now':'Began '+position(began)}</summary>
      <label>Began <select aria-label="Began" value={startId} onChange={e=>{
        setStart(e.target.value);setImmediate(false);setAssume(false);answer({});
      }}>
        <option value="">Now</option>
        {starts.map(i=><option key={ticks[i].id} value={ticks[i].id}>{position(i)}</option>)}
      </select></label>
      <small>{starts.length?'Only recorded turn starts are available.':'No recorded turns yet. Use Now for an existing effect.'}</small>
    </details>
    {began!==null&&<>
      <strong>{history.rows.length>500?'Too many checks. Choose a later start.':relevant.length+' missed · '+(history.expired?'Already expired':ended?'Ended earlier':relevant.length-historical.length+' due this turn')}</strong>
      {!!historical.length&&<>
        <label><input type="checkbox" checked={assume} onChange={e=>setAssume(e.target.checked)}/> Assume still active</label>
        {!assume&&<details><summary>Review {historical.length} earlier</summary>
          {historical.map(r=><label key={r.key}>{position(r.at)} · {actorLabel(draft,r.actor)} · {item.instructions[r.step].action}
            <select value={answers[r.key]??''} onChange={e=>answer({...answers,[r.key]:e.target.value as Outcome})}>
              <option value="">Choose outcome</option>
              {item.instructions[r.step].action==='save'&&<><option value="success">Success</option><option value="failure">Failure</option></>}
              <option value="skipped">Skip</option>
            </select></label>)}
          {ended&&<small>Success ends this effect. Later checks are cancelled.</small>}
        </details>}
      </>}
    </>}
  </div>;
  const advanced=!!(began!==null||item.source_id!==source||item.concentration||item.rounds_left!==null||item.instructions.length||
    targets.length||item.notes.trim()||item.owner_id||item.summon_ids.length);
  const options=<>
    <label className="effect-focus"><input type="checkbox" checked={item.concentration} onChange={e=>patch({concentration:e.target.checked})}/>Concentration</label>
    <label>Rounds <input type="number" min={1} max={9999} placeholder="∞" value={item.rounds_left??''}
      onChange={e=>patch({rounds_left:e.target.value?Number(e.target.value):null})}/></label>
    <CreaturePicker draft={draft} ids={targets} set={ids=>{answer({});setAssume(false);pickTargets(ids);}}/>
    {item.instructions.map((step,i)=><Instruction key={i} step={step}
      set={next=>patch({instructions:item.instructions.map((row,j)=>i===j?next:row)})}
      remove={()=>patch({instructions:item.instructions.filter((_,j)=>i!==j)})}/>)}
    {item.instructions.length<8&&<button type="button" onClick={()=>patch({instructions:[...item.instructions,blank]})}>+ Recurring step</button>}
    {timing}
    <details><summary>Notes, owner & summons</summary>
      <textarea aria-label="Notes" maxLength={1000} value={item.notes} onChange={e=>patch({notes:e.target.value})}/>
      <select aria-label="Owner" value={item.owner_id??''} onChange={e=>patch({owner_id:e.target.value||null})}>
        <option value="">Independent</option>{active.map(row=><option key={row.id} disabled={blocked.has(row.id)}
          value={row.id}>Ends with {row.name} · {actorLabel(draft,row.source_id)}</option>)}</select>
      <CreaturePicker summons draft={draft} ids={item.summon_ids} set={summon_ids=>patch({summon_ids})}/>
    </details>
  </>;
  const submit=prior?'Replace '+prior.name:condition!==undefined?'Save':standard?'Add':'Start effect';
  const field=standard?'Condition name':'Effect name';
  return <form onSubmit={e=>{
    e.preventDefault();
    if(change(()=>{
      const name=item.name.trim();
      if(!name) throw new Error('Enter a name.');
      let base=draft;
      if(draft.schema==='dmb_combat_encounter_draft_v1'){
        const actor=draft.entities.find(row=>row.id===source);
        if(!actor||condition!==undefined&&!actor.conditions.includes(condition)) throw new Error('Reopen this combatant.');
        const remaining=actor.conditions.filter(value=>value!==condition);
        if(remaining.includes(name)) throw new Error('Use a unique condition name.');
        if(!advanced&&remaining.length>=32) throw new Error('Each creature can have up to 32 conditions.');
        if(!advanced&&[...name].length>80) throw new Error('Use up to 80 characters for a condition.');
        const conditions=advanced?remaining:condition===undefined?[...remaining,name]:
          actor.conditions.map(value=>value===condition?name:value);
        base={...draft,entities:draft.entities.map(row=>row===actor?{...actor,conditions}:row)};
        if(!advanced)return base;
      }
      if(item.instructions.length&&!targets.length) throw new Error('Use Add targets to choose at least one affected creature.');
      if(item.owner_id&&blocked.has(item.owner_id)) throw new Error('Choose a different owner.');
      return applyTimed(base,{...item,name,target_ids:targets,instructions:item.instructions.map(step=>({
        ...step,instruction:step.instruction.trim()||step.action,
      }))},prior?prior.id:undefined,began,immediate,answers,assume);
    })) done();
  }}>
    <input autoFocus className="effect-name" aria-label={field} placeholder={field} maxLength={160} required
      value={item.name} onChange={e=>patch({name:e.target.value})}/>
    {standard&&!prior&&<button type="submit">{submit}</button>}
    {standard?<details className="effect-options-disclosure">
      <summary>Effect options{advanced?' · configured':''}</summary>
      <div className="effect-fields">{options}</div>
    </details>:options}
    {prior&&<p>{consequence(draft,prior.id)}</p>}
    {standard&&prior&&<button type="submit">{submit}</button>}
    {!standard&&<div className="effect-actions">
      <button type="submit">{submit}</button>
      <button type="button" onClick={done}>Cancel</button>
    </div>}
  </form>;
}
