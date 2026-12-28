import {useState} from 'react';
import {contains} from '../fictionalTime/mechanical';
import type {AnyCombatRecord} from './ManualCombatTypes';
import type {RunEncounterScope} from './runEncountersApi';
import {savedEffectProjection} from './combatApi';

export function SavedEffectHistory({record,scope}:{record:AnyCombatRecord;scope?:RunEncounterScope}){
  const [state,set]=useState<Awaited<ReturnType<typeof savedEffectProjection>>|'loading'|'failed'>();
  const [position,pick]=useState(0);
  const h=record.draft.effects?.history;
  if(!h?.intervals.length)return null;
  const point=h.ticks[position-1];
  const load=async()=>{
    set('loading');
    try {set(await savedEffectProjection(record,scope));}
    catch {set('failed');}
  };
  return <details onToggle={event=>{if(event.currentTarget.open&&!state)void load();}}>
    <summary>World history · saved revision {record.revision}</summary>
    <small>GM only · Preview from this encounter. No World changes.</small>
    {state==='loading'&&<p role="status">Checking World links…</p>}
    {state==='failed'&&<p role="alert">Saved history unavailable. <button onClick={load}>Retry</button></p>}
    {typeof state==='object'&&<>
      {state.occurrence&&<p>{record.draft.title} · {state.occurrence.placement.campaign} · Session {state.occurrence.placement.session}
        {state.occurrence.placement.place&&<> · {state.occurrence.placement.place}</>}</p>}
      {state.edges.length>0&&<select aria-label="Show effects at" value={position}
        onChange={e=>pick(Number(e.target.value))}>
        <option value={0}>All saved effects</option>
        {h.ticks.map((t,i)=><option key={t.id} value={i+1}>#{i+1} · {t.number!==null?'R'+t.number+' · ':''}
          {record.draft.entities.find(a=>a.id===t.actor)?.name} {t.kind}</option>)}
      </select>}
      {state.edges.map(edge=>{
        const span=edge.temporal_scope.payload;
        if(point&&!contains(span,h.stream,{tick_id:point.id,position}))return null;
        return <p key={edge.id}>{edge.source_label} → {edge.target_label} · {edge.name}
          <small> · #{span.start.position} – {span.stop?(span.stop.insertion?'after ':'')+'#'+span.stop.position:'active'}</small></p>;
      })}
      {state.local>0&&<p>{state.local} without matching World links · encounter only</p>}
    </>}
  </details>;
}
