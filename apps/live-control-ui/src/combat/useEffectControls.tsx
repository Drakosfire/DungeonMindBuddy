import {useRef,useState} from 'react';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {EffectPanel} from './EffectPanel';
import {actorLabel,trigger} from './EffectAuthor';
import {effectBoundary,roundNumber} from './effectTiming';
import {validEffectState} from './ongoingEffects';

export function guardLinks(next:AnyCombatDraft) {
  if(!validEffectState(next)) throw new Error('End linked effects and review summons before removing a creature.');
}

export function useEffectControls<D extends AnyCombatDraft>(
  draft:D|null,disabled:boolean,write:(before:D,next:D)=>boolean,
) {
  const undo=useRef<{before:D;after:D}|null>(null);
  const [panel,open]=useState<{source:string|null;anchor:HTMLElement}|null>(null);
  const [error,warn]=useState('');
  function track(before:D,after:D) {
    undo.current=before.effects!==after.effects&&undo.current?.before!==after?{before,after}:null;
  }
  const state=draft?.effects;
  const pending=state?.pending.length??0;
  const active=state?.active??[];
  const review=state?.review_summons.length??0;
  function close() {panel?.anchor.focus();open(null);}
  function row(id:string) {
    if(!draft)return null;
    const items=active.filter(a=>a.source_id===id||a.target_ids.includes(id)||a.summon_ids.includes(id));
    const title=items.map(a=>[a.concentration?'Concentration':'',a.name,...a.instructions.map(trigger)].filter(Boolean).join(' · ')).join(', ');
    return <button type="button" className="combat-effect-chip" disabled={disabled} aria-haspopup="dialog"
      aria-label={'Effects for '+actorLabel(draft,id)} title={title||'Add ongoing effect'}
      onClick={e=>open({source:id,anchor:e.currentTarget})}>
      {items.length?(items.some(a=>a.concentration&&a.source_id===id)?'◉ ':'◇ ')+items[0].name+(items.length>1?' +'+(items.length-1):''):'◇+'}
    </button>;
  }
  const rail=draft&&<>
    {(!!active.length||!!review||!!state?.recent.length)&&<button type="button" disabled={disabled} aria-haspopup="dialog"
      onClick={e=>open({source:null,anchor:e.currentTarget})}>{pending?pending+' due':review?'Review summons':'Effects '+active.length}</button>}
    {!!active.length&&roundNumber(draft)===null&&<button type="button" disabled={disabled} onClick={()=>{
      try{if(write(draft,effectBoundary(draft,draft,'round')))warn('');}catch(e){warn(String(e));}
    }}>Close round</button>}
    {error&&<span role="alert">{error}</span>}
    {undo.current?.after===draft&&<button type="button" disabled={disabled} onClick={()=>{
      const last=undo.current;
      if(last?.after===draft)write(draft,last.before);
    }}>Undo effect</button>}
    {panel&&!disabled&&<EffectPanel draft={draft} source={panel.source} close={close}
      commit={next=>next.schema===draft.schema&&write(draft,next as D)}/>}
  </>;
  return {track,row,rail};
}
