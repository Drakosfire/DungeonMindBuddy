import type {AnyCombatDraft} from './ManualCombatTypes';
import type {EffectInstruction, EffectPrompt, OngoingEffect} from './ongoingEffects';
import {expiredIds, settleExpired, withEffects} from './effectResolution';

function actor(draft: AnyCombatDraft) {
  return draft.schema === 'dmb_combat_encounter_draft_v1'
    ? draft.active_turn_entity_id : draft.turn.active_actor_id;
}

export function roundNumber(draft: AnyCombatDraft) {
  if (draft.schema === 'dmb_combat_encounter_draft_v1') return draft.round;
  return draft.turn.kind === 'ordered_rounds' ? draft.turn.round : null;
}

function due(active: OngoingEffect[], timing: EffectInstruction['timing'], turn: string | null) {
  const prompts: EffectPrompt[] = [];
  if (timing !== 'round' && !turn) return prompts;
  const expired = expiredIds(active);
  for (const effect of active) {
    if (expired.has(effect.id)) continue;
    effect.instructions.forEach((step, index) => {
      if (step.timing !== timing || (step.whose === 'source' && effect.source_id !== turn)) return;
      for (const target of effect.target_ids) {
        if (step.whose === 'target' && target !== turn) continue;
        prompts.push({id:crypto.randomUUID(), actor_id:target, effect_id:effect.id,
          instruction_index:index, damage:null, dc:step.dc, amount:step.amount,
          instruction:step.instruction});
        if (prompts.length > 500) throw new Error('Too many simultaneous effects. Reduce the affected targets.');
      }
    });
  }
  return prompts;
}

/** Call only on explicit progression, never on render, Save, sorting or selection repair.
 * Round instructions tick at the close of the round, before durations expire.
 * A manual round mark is separate from moving between participants.
 */
export function effectBoundary<D extends AnyCombatDraft>(
  before: D, after: D, movement: 'next' | 'previous' | 'round' = 'next',
): D {
  const state = before.effects;
  if (!state || (!state.active.length && state.cursor === state.processed)) return after;
  const from = actor(before);
  const to = actor(after);
  if (movement === 'round') {
    if (roundNumber(before) !== null) throw new Error('Round timing is already tracked.');
  } else if (before === after || (!from && !to)) return after;

  // A correction reuses a processed position even when the roster has changed.
  // Backing up before the first recorded position adds replay distance.
  if (movement === 'previous') {
    return withEffects(after, {...state, cursor:Math.max(0, state.cursor - 1),
      processed:state.processed + (state.cursor === 0 ? 1 : 0)});
  }
  const cursor = movement === 'round' ? state.cursor : state.cursor + 1;
  if (movement !== 'round' && cursor <= state.processed) return withEffects(after, {...state, cursor});

  const closeRound = movement === 'round' || (roundNumber(after) ?? 0) > (roundNumber(before) ?? 0);
  const pending = [...state.pending];
  let active = state.active;
  if (movement !== 'round') pending.push(...due(active, 'end', from));
  if (closeRound) {
    pending.push(...due(active, 'round', null));
    active = active.map(effect => effect.rounds_left
      ? {...effect, rounds_left:effect.rounds_left - 1} : effect);
  }
  if (movement !== 'round') pending.push(...due(active, 'start', to));
  return settleExpired(withEffects(after, {...state, active, pending, cursor, processed:Math.max(cursor, state.processed)}));
}
