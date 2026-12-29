import {append,historyOf,activate,terminate,roundNumber} from './mechanicalHistory';
import {isEffectShape} from './validateCombatRecovery';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {adjustManualResource} from './ManualCombatState';
import {planEffectEnd, validEffectState, type EncounterEffects, type EffectPrompt,
  type EffectReceipt, type OngoingEffect} from './ongoingEffects';

export const emptyEffects = (): EncounterEffects => ({
  active: [], pending: [], recent: [], review_summons: [], cursor: 0, processed: 0,
});

export function withEffects<D extends AnyCombatDraft>(draft: D, effects: EncounterEffects): D {
  const h=effects.history;
  if (h && (h.ticks.length>4096 || h.decisions.length>4096 || h.intervals.length>1000))
    throw new Error('History full. Open History to export and restart recording.');
  const next = {...draft, effects};
  if (!isEffectShape(effects) || !validEffectState(next)) throw new Error('Check the effect and its linked creatures.');
  if (new TextEncoder().encode(JSON.stringify(next)).length > 700 * 1024) {
    throw new Error('Encounter full. Resolve outstanding effects before continuing. If needed, export and restart History.');
  }
  return next;
}

function record(state: EncounterEffects, receipt: EffectReceipt): EncounterEffects {
  return {...state, recent: [receipt, ...state.recent].slice(0, 100)};
}

export function canEndDirectly(draft: AnyCombatDraft, item: OngoingEffect) {
  return !item.concentration && !item.owner_id && !item.instructions.length &&
    !item.target_ids.length && !item.summon_ids.length &&
    !draft.effects?.active.some(other => other.owner_id === item.id) &&
    !draft.effects?.pending.some(prompt => prompt.effect_id === item.id);
}

export function endEffect<D extends AnyCombatDraft>(draft: D, id: string): D {
  const item=draft.effects?.active.find(e=>e.id===id);
  const next=removeBranch(draft,id);
  if(item?.stages && item.owner_id && !next.effects?.active.some(e=>e.owner_id===item.owner_id))
    return settleExpired(removeBranch(next,item.owner_id));
  return settleExpired(next);
}

/** The source controls the whole cast. A recipient can leave a shared effect. */
export function endsOnlyTarget(item: OngoingEffect, actor: string) {
  return item.source_id !== actor && item.target_ids.includes(actor) && item.target_ids.length > 1;
}

export function endFromRow<D extends AnyCombatDraft>(draft: D, id: string, actor: string): D {
  const state = draft.effects;
  const item = state?.active.find(row => row.id === id);
  if (!state || !item) throw new Error('Effect no longer active.');
  if (item.source_id !== actor && !item.target_ids.includes(actor) &&
      (item.target_ids.length || !item.summon_ids.includes(actor))) {
    throw new Error('This creature is no longer affected.');
  }
  if (!endsOnlyTarget(item,actor)) return endEffect(draft,id);

  return releaseRecipient(draft,id,actor);
}

// A save releases its recipient even when that actor also created the effect.
export function releaseRecipient<D extends AnyCombatDraft>(draft:D,id:string,actor:string,stopAfter?:number):D {
  const state=draft.effects;
  const item=state?.active.find(row=>row.id===id);
  if(!state||!item?.target_ids.includes(actor)) throw new Error('This creature is no longer affected.');
  if(item.target_ids.length===1) return endEffect(draft,id);
  const targets = item.target_ids.filter(target => target !== actor);
  const active = state.active.map(row => row === item ? {...row,target_ids:targets} : row);
  const pending = state.pending.filter(row => row.effect_id !== id || row.actor_id !== actor || row.instruction_index === null);
  const history = state.history && historyOf(state);
  const span = history?.intervals.find(i => i.effect === id);
  if (history && span) {
    // Each lifetime owns its decisions and must match its live target list.
    // Record the departing target separately at the original fictional start.
    const archived = crypto.randomUUID();
    const round = roundNumber(draft);
    history.intervals = history.intervals.map(i => i === span ? {...i,targets} : i);
    history.intervals.push({...span,effect:archived,targets:[actor],
      ...(stopAfter===undefined?{}:{stop_after:stopAfter}),
      applied:append(history,'effect.applied',item.source_id,round),
      ended:append(history,'effect.ended',item.source_id,round)});
    history.decisions = history.decisions.map(d => d.effect === id && d.actor === actor
      ? {...d,effect:archived,result:d.result === 'pending' ? 'cancelled' : d.result} : d);
  }
  const next = record({...state,active,pending,...(history?{history}:{})}, {
    id:crypto.randomUUID(),effect_name:item.name,actor_name:draft.entities.find(a=>a.id===actor)!.name,
    result:'ended',instruction:'Ended for this target',value:null,
  });
  return settleExpired(withEffects(draft,next));
}

function removeBranch<D extends AnyCombatDraft>(draft: D, id: string): D {
  const state = draft.effects ?? emptyEffects();
  const {ended, remaining, reviewSummons} = planEffectEnd(state.active, id);
  const ending = new Set(ended.map(effect => effect.id));
  const next = {...state, ...terminate(state,ending,roundNumber(draft)), active: remaining,
    pending: state.pending.filter(row => !ending.has(row.effect_id)),
    review_summons: [...new Set([...state.review_summons, ...reviewSummons])]};
  const actors = new Map(draft.entities.map(actor => [actor.id, actor.name]));
  return withEffects(draft, ended.reduce((value, effect) => record(value, {
    id: crypto.randomUUID(), effect_name: effect.name, actor_name: actors.get(effect.source_id)!,
    result: 'ended', instruction: 'Effect ended', value: null,
  }), next));
}

export function beginEffect<D extends AnyCombatDraft>(draft: D, effect: OngoingEffect, replaceId?: string): D {
  const active = draft.effects?.active ?? [];
  if (effect.rounds_left === 0 || (effect.owner_id && expiredIds(active).has(effect.owner_id))) {
    throw new Error('Choose an active owner and a positive duration.');
  }
  if (active.some(item => item.id === effect.id)) throw new Error('Effect already active.');
  const previous = effect.concentration && active.find(item => item.concentration && item.source_id === effect.source_id);
  if ((previous ? previous.id : undefined) !== replaceId) throw new Error('Check concentration before replacing it.');
  const base = previous ? endEffect(draft, previous.id) : draft;
  const state = base.effects ?? emptyEffects();
  return withEffects(base, {...state, history:activate(state,effect,roundNumber(base)), active: [...state.active, effect]});
}

function positive(amount: number) {
  if (!Number.isSafeInteger(amount) || amount < 1 || amount > 999999) {
    throw new Error('Enter a positive whole amount up to 999999.');
  }
}

/** Called only for an explicit damage event, never for an HP field correction. */
export function damageCheck<D extends AnyCombatDraft>(draft: D, actorId: string, amount: number): D {
  for(const item of draft.effects?.active??[]){
    if(item.stages?.ends_on_damage&&item.target_ids.includes(actorId)){
      positive(amount);
      draft=endEffect(draft,item.id);
    }
  }
  const state = draft.effects;
  const focus = state?.active.find(item => item.concentration && item.source_id === actorId);
  if (!state || !focus || expiredIds(state.active).has(focus.id)) return draft;
  positive(amount);
  const check: EffectPrompt = {id: crypto.randomUUID(), effect_id: focus.id, actor_id: actorId,
    instruction_index: null, instruction: 'Concentration', damage: amount, amount: '', dc: null};
  return withEffects(draft, {...state, pending: [...state.pending, check]});
}

export function promptAction(parent: OngoingEffect, row: EffectPrompt) {
  return row.instruction_index === null ? 'save' : parent.instructions[row.instruction_index].action;
}

type Decision = {
  result: Exclude<EffectReceipt['result'], 'ended'>;
  value?: number;
  resource?: string;
};

function adjust<D extends AnyCombatDraft>(draft: D, id: string, damage: boolean, amount: number, resource?: string): D {
  positive(amount);
  if (draft.schema === 'dmb_combat_encounter_draft_v2') {
    if (!resource) throw new Error('Choose a resource to adjust.');
    return {...draft, entities: draft.entities.map(actor => {
      if (actor.id !== id) return actor;
      const resources = actor.values.resources;
      if (!Object.hasOwn(resources, resource)) throw new Error('Choose an available resource.');
      const adjusted = adjustManualResource(resources[resource], damage ? -1 : 1, amount);
      return {...actor, values: {...actor.values, resources: {...resources, [resource]: adjusted}}};
    })};
  }
  return {...draft, entities: draft.entities.map(actor => {
    if (actor.id !== id) return actor;
    const hp = Number(actor.hp);
    if (!String(actor.hp ?? '').trim() || !Number.isSafeInteger(hp)) throw new Error('Enter numeric HP first.');
    const absorbed = damage ? Math.min(actor.temp_hp, amount) : 0;
    const maximum = String(actor.max_hp ?? '').trim() ? Number(actor.max_hp) : NaN;
    const cap = Number.isSafeInteger(maximum) ? Math.max(hp, maximum) : 999999;
    const value = damage ? Math.max(Math.min(0, hp), hp - (amount - absorbed)) : Math.min(hp + amount, cap);
    if (Math.abs(value) > 999999) throw new Error('HP exceeds the supported range.');
    return {...actor, hp: value, temp_hp: actor.temp_hp - absorbed};
  })};
}

export function editPrompt<D extends AnyCombatDraft>(draft: D, edited: EffectPrompt): D {
  const state = draft.effects;
  if (!state?.pending.some(row => row.id === edited.id)) throw new Error('Decision already closed.');
  if (!edited.instruction.trim() || edited.instruction.length > 160 || edited.amount.length > 40
      || (edited.dc !== null && (!Number.isInteger(edited.dc) || edited.dc < 0 || edited.dc > 9999))) {
    throw new Error('Check the instruction, amount and DC.');
  }
  const {instruction, amount, dc} = edited;
  return withEffects(draft, {...state, pending: state.pending.map(row =>
    row.id === edited.id ? {...row, instruction, amount, dc} : row)});
}

export function recoveryBlocked(draft:AnyCombatDraft,actor:string) {
  return draft.schema==='dmb_combat_encounter_draft_v1' && draft.effects?.active.some(
    item=>item.prevention?.operation==='regain_hp'&&item.target_ids.includes(actor));
}

/** One immutable draft change covers the receipt, resources and any linked checks. */
export function resolvePrompt<D extends AnyCombatDraft>(draft: D, id: string, decision: Decision): D {
  const state = draft.effects;
  const row = state?.pending.find(item => item.id === id);
  if (!state || !row) throw new Error('Decision already closed.');
  const parent = state.active.find(effect => effect.id === row.effect_id)!;
  const actor = draft.entities.find(item => item.id === row.actor_id)!;
  const action = promptAction(parent, row);
  const {result, value, resource} = decision;
  if (result !== 'skipped' && (action === 'save') !== (result === 'success' || result === 'failure')) {
    throw new Error('Choose a valid outcome for this decision.');
  }
  if(result==='applied'&&action==='healing'&&recoveryBlocked(draft,row.actor_id))
    throw new Error('HP recovery is blocked for this creature. Skip this occurrence.');
  const changesResource = result === 'applied' && (action === 'damage' || action === 'healing');
  const history=state.history && {...state.history,decisions:state.history.decisions.map(d=>
    d.id===id ? {...d,result} : d)};
  const updated = record({...state, ...(history?{history}:{}), pending: state.pending.filter(item => item.id !== id)}, {
    id, result, actor_name: actor.name, effect_name: parent.name, instruction: row.instruction,
    value: changesResource ? value ?? null : action === 'save' ? row.dc : null,
  });
  if (changesResource) {
    const changed = withEffects(adjust(draft, actor.id, action === 'damage', value ?? 0, resource), updated);
    return settleExpired(action === 'damage' ? damageCheck(changed, actor.id, value!) : changed);
  }
  const base = withEffects(draft, updated);
  if(parent.delayed)return endEffect(base,parent.id);
  if(parent.stages){
    if(result==='skipped')throw Error('Resolve the saving throw or end this effect.');
    if(result==='success')return endEffect(base,parent.id);
    const first=parent.stages.phase==='first';
    const active=updated.active.map((e):OngoingEffect=>e.id!==parent.id?e:{
      ...e,name:first?parent.stages!.initial:parent.stages!.final,
      stages:{...parent.stages!,phase:first?'repeat':'final'},
      ...(first&&base.schema==='dmb_combat_encounter_draft_v1'&&base.active_turn_entity_id===row.actor_id?
        {end_queued_for:row.actor_id}:{})
    });
    return settleExpired(withEffects(base,{...updated,active}));
  }
  if(result==='success' && row.instruction_index!==null &&
      parent.instructions[row.instruction_index].ends_on_success==='recipient'){
    return releaseRecipient(base,parent.id,row.actor_id);
  }
  const ends = row.instruction_index === null ? result === 'failure'
    : result === 'success' && parent.instructions[row.instruction_index].ends_on_success;
  return settleExpired(ends ? endEffect(base, parent.id) : base);
}

/** Zero marks an elapsed duration whose last decisions can still be resolved. */
export function expiredIds(active: OngoingEffect[]) {
  const expired = new Set<string>();
  for (const item of active) {
    if (item.rounds_left === 0 && !expired.has(item.id)) {
      for (const linked of planEffectEnd(active, item.id).ended) expired.add(linked.id);
    }
  }
  return expired;
}

export function settleExpired<D extends AnyCombatDraft>(draft: D): D {
  let next = draft;
  for (const item of draft.effects?.active ?? []) {
    if (item.rounds_left !== 0 || !next.effects?.active.some(row => row.id === item.id)) continue;
    const branch = new Set(planEffectEnd(next.effects.active, item.id).ended.map(effect => effect.id));
    if (!next.effects.pending.some(row => branch.has(row.effect_id))) next = removeBranch(next, item.id);
  }
  return next;
}

/** Explicit checkpoint after exporting history. Existing effects resume using
 * the saved pre-history format, including queued markers and pending IDs. */
export function checkpoint<D extends AnyCombatDraft>(draft:D):D {
  if (!draft.effects?.history) return draft;
  const state={...draft.effects};
  if (state.cursor<state.processed) throw Error('Return to the latest turn before restarting history.');
  // Preserve the last start per current participant, in chronological order.
  const history=draft.effects.history;
  const anchors = new Map((state.anchors??[]).map(a=>[a.actor,a]));
  for(const {kind,actor,id} of history.ticks)if(kind==='turn.start'&&actor){
    anchors.delete(actor);
    anchors.set(actor,{actor,id,stream:history.stream});
  }
  const kept=[...anchors.values()].filter(a=>draft.entities.some(e=>e.id===a.actor));
  if(kept.length)state.anchors=kept;
  else delete state.anchors;
  delete state.history;
  return withEffects(draft,state);
}
