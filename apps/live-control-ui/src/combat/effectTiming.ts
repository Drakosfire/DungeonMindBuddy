import type {AnyCombatDraft} from './ManualCombatTypes';
import type {EffectInstruction, EffectPrompt, OngoingEffect} from './ongoingEffects';
import {emptyEffects,endEffect,expiredIds, settleExpired, withEffects} from './effectResolution';

function clockOwner(item:OngoingEffect) {
  return item.next_attack?.until==='end_of_recipients_next_turn' ? item.target_ids[0] : item.source_id;
}

function actor(draft: AnyCombatDraft) {
  return draft.schema === 'dmb_combat_encounter_draft_v1'
    ? draft.active_turn_entity_id : draft.turn.active_actor_id;
}

import {traverseRecorded} from './combatTurn';
import {advanceCycle} from '../fictionalTime/cycle';
import {append,historyOf,match,roundNumber} from './mechanicalHistory';
export {roundNumber} from './mechanicalHistory';
type History = ReturnType<typeof historyOf>;

function due(h:History, number:number|null, active: OngoingEffect[], timing: EffectInstruction['timing'], turn: string | null) {
  const prompts: EffectPrompt[] = [];
  if (timing !== 'round' && !turn) return prompts;
  const kind=timing==='round'?'round.end':timing==='start'?'turn.start':'turn.end';
  // Departure may already have been recorded by a hold. Explicit round
  // marks on roundless profiles always establish a new boundary.
  let at=-1;
  if (timing==='end' || (timing==='round' && number!==null)) {
    for (let i=h.ticks.length-1;i>=0;i--) {
      const prior=h.ticks[i];
      if (prior.kind==='turn.start') break;
      if (prior.kind===kind) {
        if (prior.actor===turn && prior.number===number) at=i;
        break;
      }
    }
  }
  if (at<0) at=append(h,kind,turn,number);
  const spans=new Map(h.intervals.map(span=>[span.effect,span.began]));
  const issued=new Set(h.decisions.filter(d=>d.at>=at).map(d=>JSON.stringify([d.effect,d.step,d.at,d.actor])));
  const expired = expiredIds(active);
  for (const effect of active) {
    if (expired.has(effect.id)) continue;
    if(effect.delayed&&!effect.delayed.turn_started)continue;
    if(effect.stages&&effect.stages.phase!=='repeat')continue;
    if (timing === 'end' && effect.end_queued_for === turn) continue;
    if (timing === 'round' && effect.round_queued) continue;
    effect.instructions.forEach((step, index) => {
      if (step.timing !== timing || (step.whose === 'source' && effect.source_id !== turn)) return;
      const began=spans.get(effect.id);
      // New work during an open hold is effective at application, while
      // the original departure supplies the selector and remains unique.
      const effective=Math.max(at,began??at);
      for (const key of match(h,at,effect,index,Math.min(at,began??at))) {
        const target=key[4];
        if (issued.has(JSON.stringify([effect.id,index,effective,target]))) continue;
        const id=crypto.randomUUID();
        if (began!==undefined) h.decisions.push({id,actor:target,effect:effect.id,step:index,at:effective,result:'pending'});
        prompts.push({id, actor_id:target, effect_id:effect.id,
          instruction_index:index, damage:null, dc:step.dc, amount:step.amount,
          instruction:step.instruction});
        if (prompts.length > 500) throw new Error('Too many simultaneous effects. Reduce the affected targets.');
      }
    });
  }
  return prompts;
}

/** Queue outgoing decisions without moving, ticking durations or starting the next actor.
 * Only mark the effects actually queued, so new effects can still fire before leaving.
 */
export function prepareTurn<D extends AnyCombatDraft>(before:D, after:D): D | null {
  const state=before.effects;
  if (!state) return null;
  if (state.pending.length) return before;
  const from=actor(before);
  if (!from || before===after || state.cursor<state.processed) return null;
  const wraps=(roundNumber(after)??0)>(roundNumber(before)??0);
  const history=historyOf(state);
  const ending=due(history,roundNumber(before),state.active,'end',from);
  const rounding=wraps&&!ending.length?due(history,roundNumber(before),state.active,'round',null):[];
  if (!ending.length && !rounding.length) return null;
  const endIds=new Set(ending.map(row=>row.effect_id));
  const roundIds=new Set(rounding.map(row=>row.effect_id));
  const active=state.active.map(item=>({
    ...item,
    ...(endIds.has(item.id)?{end_queued_for:from}:{}),
    ...(roundIds.has(item.id)?{round_queued:true}:{}),
  }));
  return withEffects(before,{...state,history,active,pending:[...ending,...rounding]});
}

/** Call only on explicit progression, never on render, Save, sorting or selection repair.
 * Round instructions tick at the close of the round, before durations expire.
 * A manual round mark is separate from moving between participants.
 */
export function effectBoundary<D extends AnyCombatDraft>(
  before: D, after: D, movement: 'next' | 'previous' | 'round' = 'next',
): D {
  const state = before.effects ?? emptyEffects();
  const from = actor(before);
  const to = actor(after);
  if (movement === 'round') {
    if (roundNumber(before) !== null) throw new Error('Round timing is already tracked.');
  } else if (before === after || (!from && !to)) return after;

  if (before.schema==='dmb_combat_encounter_draft_v1' && after.schema===before.schema && movement!=='round' &&
      (movement==='previous' || state.cursor<state.processed)) {
    const recorded = traverseRecorded({...before,entities:after.entities},movement);
    if (recorded) return {...after,active_turn_entity_id:recorded.active_turn_entity_id,
      round:recorded.round,effects:recorded.effects} as D;
  }
  // Fallback for older unrecorded positions and manual profiles.
  // Backing up before the first recorded position adds replay distance.
  if (movement === 'previous') {
    return withEffects(after, {...state, cursor:Math.max(0, state.cursor - 1),
      processed:state.processed + (state.cursor === 0 ? 1 : 0)});
  }
  const cursor = movement === 'round' ? state.cursor : state.cursor + 1;
  if (movement !== 'round' && cursor <= state.processed) {
    const replay = {...state, cursor};
    delete replay.retcon;
    return withEffects(after, replay);
  }

  const closeRound = movement === 'round' || (roundNumber(after) ?? 0) > (roundNumber(before) ?? 0);
  let history=historyOf(state);
  let pending = [...state.pending];
  let active = state.active;
  let recent=state.recent;
  if (movement !== 'round') pending.push(...due(history,roundNumber(before),active, 'end', from));
  if (movement !== 'round') {
    // Finish the outgoing turn before recording the new round or actor.
    for (const item of active) {
      // Changing the selected row doesn't extend the original turn.
      const start=item.standard?.until==="next_end"?
        [...history.ticks].reverse().find(t=>t.kind==="turn.start"&&t.actor===from)?.id??
        state.anchors?.find(a=>a.actor===from)?.id:undefined;
      const nextEnd=item.standard?.until==="next_end"&&start!==undefined&&item.standard.value!=="start:"+start;
      const ownEnd=clockOwner(item)===from&&(nextEnd||item.next_attack?.turn_started||
        item.terrain?.source_turn_started||item.condition?.source_turn_started||item.prevention?.source_turn_started);
      if ((item.activation??item.standard)?.until!=="turn_end"&&!ownEnd) continue;
      const closed=endEffect({...before,effects:{...state,history,active,pending,recent}},item.id).effects!;
      ({active,pending,recent}=closed);
      history=historyOf(closed);
    }
  }
  if (closeRound) {
    pending.push(...due(history,roundNumber(before),active, 'round', null));
    active = active.map(effect => effect.rounds_left
      ? {...effect, rounds_left:effect.rounds_left - 1} : effect);
  }
  const finished = new Set<string>();
  if (movement === 'next' && before.schema === 'dmb_combat_encounter_draft_v1' && from && to) {
    const order = before.entities.map(entity => entity.id);
    active = active.map(item => {
      const interval = item.roll_grant ?? item.sense ?? (item.speed?.expires === 'elapsed' ? item.speed : undefined);
      if (!interval) return item;
      const clock = advanceCycle(interval, order, from, to, item.source_id, closeRound, before.round_start_entity_id ?? to);
      if (!clock) {
        finished.add(item.id);
        return item;
      }
      if (item.roll_grant) return {...item, roll_grant:{...item.roll_grant,...clock}};
      if (item.sense) return {...item, sense:{...item.sense,...clock}};
      if (item.speed?.expires !== 'elapsed') return item;
      return {...item, speed:{...item.speed,...clock}};
    });
  }
  // Clear only on a real forward boundary. Back and replay must retain the hold.
  active = active.map(item => {
    const next = {...item};
    if (movement !== 'round') {
      delete next.end_queued_for;
      if(next.prevention?.expires==='source_next_end'&&next.source_id===to)
        next.prevention={...next.prevention,source_turn_started:true};
      if(next.delayed&&next.delayed.target===to)
        next.delayed={...next.delayed,turn_started:true};
      if(next.next_attack&&clockOwner(next)===to)
        next.next_attack={...next.next_attack,turn_started:true};
      if(next.terrain&&next.source_id===to)
        next.terrain={...next.terrain,source_turn_started:true};
      if(next.condition&&next.source_id===to)
        next.condition={...next.condition,source_turn_started:true};
    }
    if (closeRound) delete next.round_queued;
    return next;
  });
  if (movement !== 'round') pending.push(...due(history,roundNumber(after),active, 'start', to));
  let next=settleExpired(withEffects(after, {...state, history, active, pending, recent, cursor, processed:Math.max(cursor, state.processed)}));
  if(movement!=='round') for(const item of active) {
    if(finished.has(item.id)) next=endEffect(next,item.id);
    if(to!==null&&item.prevention?.expires==='target_next_start'&&item.target_ids.includes(to)) next=endEffect(next,item.id);
    if((item.activation??item.standard)?.until==="next_start"&&item.source_id===to) next=endEffect(next,item.id);
    if(item.speed?.expires==='source_next_start'&&item.source_id===to) next=endEffect(next,item.id);
  }
  return next;
}
