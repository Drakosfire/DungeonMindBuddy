import {checkpoint,beginEffect,canEndDirectly,endFromRow,releaseRecipient,endsOnlyTarget,endEffect,expiredIds} from './effectResolution';
import {useRef,useState} from 'react';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {EffectPanel} from './EffectPanel';
import {actorLabel,consequence,trigger} from './EffectAuthor';
import {effectBoundary,prepareTurn,roundNumber} from './effectTiming';
import {remainingRounds,strongestSpeed,rowEffects,validEffectState} from './ongoingEffects';

export function lostActivation(before:AnyCombatDraft,after:AnyCombatDraft){
  return before.effects?.active.some(e=>(e.activation||e.standard)&&!after.effects?.active.some(n=>n.id===e.id));
}

export function guardLinks(next:AnyCombatDraft) {
  if(!validEffectState(next)) throw new Error('End linked effects and review summons before removing a creature.');
}

export function useEffectControls<D extends AnyCombatDraft>(
  draft:D|null,disabled:boolean,write:(before:D,next:D)=>boolean,savedHistory?:React.ReactNode,settle?:import('./LaterRoll').Settle,
) {
  const undo=useRef<{before:D;after:D}|null>(null);
  const [panel,open]=useState<{source:string|null;anchor:HTMLElement;turn?:boolean;resume?:(resolved:D)=>D;editor?:{condition?:string}}|null>(null);
  const [error,warn]=useState('');
  const [exported,setExported]=useState<D|null>(null);
  function track(before:D,after:D) {
    const a=before.effects,b=after.effects;
    // Removed server-issued terms cannot be re-created by a draft save.
    if (lostActivation(before,after)) {
      undo.current=null;
      return;
    }
    if (a?.retcon!==b?.retcon) { undo.current=null; return; }
    if (a!==b && (a?.cursor!==b?.cursor || a?.processed!==b?.processed) &&
        !a?.pending.length && !b?.pending.length && (a?.recent.length??0)===(b?.recent.length??0) &&
        JSON.stringify(a?.active??[])===JSON.stringify(b?.active??[])) {
      undo.current=null;
      return;
    }
    undo.current=before.effects!==after.effects&&undo.current?.before!==after?{before,after}:null;
  }
  const state=draft?.effects;
  const pending=state?.pending.length??0;
  const active=state?.active??[];
  const expired=expiredIds(active);
  const review=state?.review_summons.length??0;
  function close() {panel?.anchor.focus();open(null);}
  function advance(next:D,resume?:(resolved:D)=>D) {
    if (!draft || disabled) return false;
    try {
      const held=prepareTurn(draft,next);
      if (!held) return write(draft,effectBoundary(draft,next));
      if (held===draft || write(draft,held)) {
        open({source:null,anchor:document.activeElement as HTMLElement,turn:true,resume});
      }
    } catch (caught) { warn(String(caught)); }
    return false;
  }
  function row(id:string) {
    if(!draft)return null;
    const actor=actorLabel(draft,id);
    const focus=active.find(a=>a.source_id===id&&a.concentration);
    const related=rowEffects(active,id);
    const stopped=active.some(e=>e.roll_grant?.retry&&e.target_ids.includes(id));
    const speedWinners=strongestSpeed(active,id);
    const standard=draft.schema==='dmb_combat_encounter_draft_v1';
    const simple=standard?related.filter(item=>canEndDirectly(draft,item)):[];
    const items=related.filter(item=>!simple.includes(item));
    const conditions=draft.schema==='dmb_combat_encounter_draft_v1'
      ?draft.entities.find(entity=>entity.id===id)?.conditions??[]:[];
    const title=[...conditions,...items.map(a=>[a.name,...a.instructions.map(trigger)].join(' · '))].join(', ');
    const label=(focus&&focus.name!=='Concentration'?focus.name:items.find(a=>a!==focus)?.name);
    const count=items.length;
    return <>
      {standard&&[...items,...simple].flatMap(item=>{
        const interval=item.roll_grant??item.sense??(item.speed?.expires==='elapsed'?item.speed:null);
        const elapsed=!!interval;
        const applies=item.speed && speedWinners.get(item.speed.action)===item;
        const both=(item.condition||item.roll_grant||(elapsed&&applies))&&item.source_id===id&&item.target_ids.includes(id)&&item.target_ids.length>1;
        return (both?[true,false]:[false]).map(whole=>{
        const cast=active.some(child=>child.owner_id===item.id&&child.stages);
        const selfOnly=both&&!whole;
        const all=!selfOnly&&(cast||(item.source_id===id&&item.target_ids.length>1));
        const castScope=elapsed&&item.source_id===id&&!selfOnly&&(whole||!applies);
        const recipients=castScope?item.target_ids.map(target=>actorLabel(draft,target)).join(', '):'';
        const endLabel=castScope?'End '+item.name+' from '+actor+' for '+recipients:null;
        const origin=((elapsed&&id!==item.source_id)||item.condition||item.prevention||item.next_attack||item.delayed)&&!all?' · '+actorLabel(draft,item.source_id):'';
        const local=selfOnly||endsOnlyTarget(item,id)||item.stages;
        const display=item.roll_grant?.retry&&item.target_ids.includes(id)?item.roll_grant.retry.condition+" · Speed 0":item.delayed?item.name+' · '+item.delayed.count+'d'+item.delayed.sides:item.next_attack?(item.next_attack.role==='defender'?'Adv. against':'Disadv. next attack'):item.terrain?item.terrain.terrain:item.prevention?(item.prevention.operation==='regain_hp'?'No HP recovery':'No opportunity attacks'):!whole&&item.condition&&item.target_ids.includes(id)?item.condition.name:item.name;
        return <span key={JSON.stringify([item.id,whole])} className="combat-roster-condition">
        <button type="button" className="combat-effect-name" disabled={disabled} aria-haspopup="dialog"
          title={item.next_attack?item.name+origin+(item.next_attack.role==='defender'?' · Advantage on the next attack against '+actor:' · Disadvantage on the next attack by '+actor):item.terrain?item.name+' · Until the end of '+actorLabel(draft,item.source_id)+'’s '+(item.terrain.source_turn_started?'current':'next')+' turn':item.condition||item.prevention?item.name+origin:interval?item.name+origin+(recipients?' → '+recipients:'')+' · '+remainingRounds(interval.remaining_cycles):item.speed?item.name+' · Until '+actorLabel(draft,item.source_id)+'’s next turn':[item.name,...item.instructions.map(trigger)].join(' · ')}
          onClick={e=>open({source:id,anchor:e.currentTarget})}>{items.includes(item)?'◇ ':''}{item.sense&&item.target_ids.includes(id)?display+' · '+item.sense.feet+' ft':item.speed && !whole && applies&&!stopped?'Speed '+(item.speed.kind==='increase_speed'?'+':'−')+item.speed.feet+' ft':display}{cast&&item.target_ids.length===0&&related.some(child=>child.owner_id===item.id&&child.name===item.name)?' (cast)':''}</button>
        <button type="button" disabled={disabled} aria-label={endLabel??'End '+display+(all?' for all targets from ':' for ')+actor+origin}
          title={endLabel??(local?'End only for '+actor:(all?'End for all targets. ':'')+consequence(draft,item.id))+origin}
          onClick={()=>{
            try {
              if(write(draft,selfOnly?releaseRecipient(draft,item.id,id):endFromRow(draft,item.id,id)))warn('');
            } catch(e){warn(String(e));}
          }}>×</button>
      </span>})})}
      <button type="button" className="combat-effect-chip" disabled={disabled} aria-haspopup="dialog"
        aria-label={'Effects for '+actor} aria-description={conditions.join(', ')} title={standard?'Add condition':title||'Add ongoing effect'}
        onClick={e=>open({source:id,anchor:e.currentTarget,editor:standard?{}:undefined})}>
        {!standard&&label?'◇ '+label+(count>1?' +'+(count-1):''):'◇+'}
      </button>
    </>;
  }
  function concentration(id:string) {
    if(!draft)return null;
    const actor=actorLabel(draft,id);
    const focus=active.find(a=>a.source_id===id&&a.concentration);
    const checking=focus&&state?.pending.some(p=>p.effect_id===focus.id&&p.instruction_index===null);
    const toggle=()=>{
      try {
        const next=focus?endEffect(draft,focus.id):beginEffect(draft,{
          id:crypto.randomUUID(),source_id:id,name:'Concentration',concentration:true,
          target_ids:[],summon_ids:[],owner_id:null,rounds_left:null,notes:'',instructions:[],
        });
        if(write(draft,next))warn('');
      } catch(e){warn(String(e));}
    };
    const final=focus&&expired.has(focus.id);
    return <button type="button" className="combat-icon combat-concentration" disabled={disabled}
      aria-label={(final?'Final concentration decisions for ':'Concentration for ')+actor}
      aria-pressed={final?undefined:!!focus} aria-haspopup={final?'dialog':undefined}
      title={final?'Resolve final concentration decisions':focus?'End '+focus.name+(checking?' · Check pending':''):'Start concentration'}
      onClick={final?e=>open({source:null,anchor:e.currentTarget}):toggle}>
      <span className="combat-brain" aria-hidden="true"/>
      {(checking||final)&&<span className="combat-check-badge" aria-hidden="true">!</span>}
    </button>;
  }
  const rail=draft&&<>
    {(!!active.length||!!review||!!state?.recent.length||!!state?.history?.intervals.length)&&<button type="button" disabled={disabled} aria-haspopup="dialog"
      className={pending?"combat-decisions-due":undefined} title={pending?"Resolve before advancing":undefined}
      onClick={e=>open({source:null,anchor:e.currentTarget})}>{pending?pending+' due':review?'Review summons':'Effects '+active.length}</button>}
    {!!active.length&&roundNumber(draft)===null&&<button type="button" disabled={disabled||!!pending} onClick={()=>{
      try{if(write(draft,effectBoundary(draft,draft,'round')))warn('');}catch(e){warn(String(e));}
    }}>Close round</button>}
    {state?.history && (state.history.ticks.length>=3000 || state.history.decisions.length>=3000 ||
      state.history.intervals.length>=800 || !!error || JSON.stringify(draft).length>150000) &&
      <details><summary>History</summary>
        <p>Restarting removes earlier timing from this encounter. Active effects and due checks stay.</p>
        <button type="button" disabled={disabled} onClick={()=>{
          const a=document.createElement('a');
          a.href=URL.createObjectURL(new Blob([JSON.stringify(state.history)],{type:'application/json'}));
          a.download='combat-history.json';a.click();
          setTimeout(()=>URL.revokeObjectURL(a.href),60000);
          setExported(draft);
        }}>Export history</button>
        {exported===draft&&<button type="button" disabled={disabled||state.cursor<state.processed}
          title={state.cursor<state.processed?'Return to the latest turn before restarting history':undefined} onClick={()=>{
          if(write(draft,checkpoint(draft))){setExported(null);warn('');}
        }}>I saved the file · Restart history</button>}
      </details>}
    {error&&<span role="alert">{error}</span>}
    {undo.current?.after===draft&&<button type="button" disabled={disabled} onClick={()=>{
      const last=undo.current;
      if(last?.after===draft)write(draft,last.before);
    }}>Undo effect</button>}
    {panel&&!disabled&&<EffectPanel settle={settle} savedHistory={savedHistory} draft={draft} source={panel.source} turn={panel.turn} advancing={!!panel.resume} editor={panel.editor} close={close}
      commit={next=>{
        if(next.schema!==draft.schema)return false;
        const resolved=next as D;
        let result=resolved;
        let done=panel.turn&&!resolved.effects?.pending.length;
        if(done&&panel.resume){
          // Recompute from the decision, preserving resource changes and checking
          // later outgoing phases before entering the next turn exactly once.
          const destination=panel.resume(resolved);
          const held=prepareTurn(resolved,destination);
          result=held??effectBoundary(resolved,destination);
          done=!held;
        }
        if(!write(draft,result))return false;
        if(done)close();
        return true;
      }}/>}
  </>;
  function editCondition(source:string,condition:string,anchor:HTMLElement) {
    open({source,anchor,editor:{condition}});
  }
  const cue=pending?{
    'aria-haspopup':'dialog' as const,
    'aria-description':pending+' due. Resolve to advance.',
    title:'Resolve checks and advance',
    'data-turn-due':pending,
  }:{};
  function resolveCast(){
    open({source:null,anchor:document.activeElement as HTMLElement,turn:true});
  }
  return {advance,pending,cue,track,row,concentration,rail,editCondition,resolveCast};
}
