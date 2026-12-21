import type {AnyCombatDraft} from './ManualCombatTypes';
import type {Boundary, EncounterEffects, MechanicalHistory, OngoingEffect} from './ongoingEffects';
import {occurrences, type Subscription} from '../fictionalTime/mechanical';

export function roundNumber(draft: AnyCombatDraft) {
  if (draft.schema === 'dmb_combat_encounter_draft_v1') return draft.round;
  return draft.turn.kind === 'ordered_rounds' ? draft.turn.round : null;
}

export function historyOf(state: EncounterEffects): MechanicalHistory {
  const h=state.history;
  return h ? {...h,ticks:[...h.ticks],intervals:[...h.intervals],decisions:[...h.decisions]}
    : {version:1,stream:crypto.randomUUID(),ticks:[],intervals:[],decisions:[]};
}

export function append(h:MechanicalHistory, kind:Boundary['kind'], actor:string|null, number:number|null) {
  return h.ticks.push({id:crypto.randomUUID(),kind,actor,number})-1;
}

export function activate(state:EncounterEffects, effect:OngoingEffect, number:number|null, began?:number) {
  const h=historyOf(state);
  const applied=append(h,'effect.applied',effect.source_id,number);
  h.intervals.push({effect:effect.id,name:effect.name,source:effect.source_id,targets:effect.target_ids,
    applied,began:began??applied,ended:null});
  return h;
}

export function terminate(state:EncounterEffects, ending:Set<string>, number:number|null) {
  if (!state.history) return {};
  const h=historyOf(state);
  h.intervals=h.intervals.map(i=>ending.has(i.effect) && i.ended===null
    ? {...i,ended:append(h,'effect.ended',i.source,number)} : i);
  h.decisions=h.decisions.map(d=>ending.has(d.effect)&&d.result==='pending'?{...d,result:'cancelled'}:d);
  return {history:h};
}

export function match(h:MechanicalHistory, at:number, effect:OngoingEffect, index:number, begin:number) {
  const t=h.ticks[at];
  const step=effect.instructions[index];
  const sub:Subscription={
    kind:step.timing==='round'?'round.end':'turn.'+step.timing,
    selector:step.whose==='target'?'affected':step.whose==='source'?'source':'all',
    step_id:String(index),first:'next_match',mode:'required',termination:step.ends_on_success==='recipient'?'recipient':step.ends_on_success?'instance':'none',
  };
  return occurrences({stream_id:h.stream,tick_id:t.id,cause_id:t.id,kind:t.kind,position:at+1,
    subject_id:t.actor??undefined}, {kind:'interval',stream_id:h.stream,
      start:{tick_id:h.ticks[begin].id,position:begin+1}},effect.id,sub,effect.source_id,effect.target_ids);
}
