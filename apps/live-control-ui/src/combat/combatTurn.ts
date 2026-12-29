import {recordedTurns} from './ongoingEffects';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';

export function isCombatantInAction(entity: CombatEntity): boolean {
  return !entity.defeated && !entity.waiting_to_enter;
}

export function rollsEnemyInitiative(entity: CombatEntity): boolean {
  return entity.companion?.initiative!=="after" && entity.team === "enemy" && isCombatantInAction(entity);
}

export function rollEnemyInitiative(entities: CombatEntity[], d20 = () => Math.floor(Math.random() * 20) + 1): CombatEntity[] {
  return entities.map(entity => {
    if (!rollsEnemyInitiative(entity)) return entity;
    const dex = entity.mechanics_snapshot?.resource.definition.abilities.dexterity;
    const bonus = entity.player_sheet?.initiative_bonus ?? (dex == null ? 0 : Math.floor((dex - 10) / 2));
    const init = d20() + bonus;
    if (Math.abs(init) > 999) throw new Error("Initiative exceeds the supported range for " + entity.name);
    return {...entity, init};
  });
}

export function stepCombatTurn(current: CombatEncounterDraft, direction: "next" | "previous"): CombatEncounterDraft {
  const living = current.entities.filter(isCombatantInAction);
  if (living.length === 0) return current;
  const activeIndex = living.findIndex((entity) => entity.id === current.active_turn_entity_id);
  if (activeIndex < 0) {
    return {
      ...current,
      active_turn_entity_id: living[0]?.id ?? null,
      round_start_entity_id: current.round_start_entity_id ?? living[0]?.id ?? null,
    };
  }
  const from = activeIndex;
  const nextIndex = (from + (direction === "next" ? 1 : living.length - 1)) % living.length;
  const anchorIndex = current.entities.findIndex(entity => entity.id === current.round_start_entity_id);
  const anchoredOrder = anchorIndex < 0 ? current.entities
    : [...current.entities.slice(anchorIndex), ...current.entities.slice(0, anchorIndex)];
  const roundStart = anchoredOrder.find(isCombatantInAction)?.id;
  const wrapped = direction === "next" ? living[nextIndex]?.id === roundStart : living[from]?.id === roundStart;
  return {
    ...current,
    active_turn_entity_id: living[nextIndex]?.id ?? null,
    round: Math.max(1, current.round + (wrapped ? (direction === "next" ? 1 : -1) : 0)),
    round_start_entity_id: current.round_start_entity_id ?? living[0]?.id ?? null,
  };
}

/** Follow the mechanical record across reordered or departed participants.
 * A saved legacy cursor may precede the retained history. In that case
 * Next returns to the first known turn and never fabricates a new start. */
export function traverseRecorded(draft: CombatEncounterDraft, direction:'next'|'previous') {
  const state = draft.effects;
  if (!state || (direction==='next' && state.cursor===state.processed)) return;
  const turns = recordedTurns(state);
  if (direction==='previous') {
    if (state.pending.length) return;
    const tip = turns.at(-1);
    if (state.cursor===state.processed &&
        (tip?.actor!==draft.active_turn_entity_id || tip.number!==draft.round)) return;
  }
  const offset = state.processed - turns.length + 1;
  const eligible = new Set(draft.entities.filter(isCombatantInAction).map(row=>row.id));
  const move = direction==='next' ? 1 : -1;
  for (let i=Math.max(0,state.cursor-offset+move); i>=0 && i<turns.length; i+=move) {
    const cursor = offset+i;
    if (cursor<0 || (move<0 && cursor>=state.cursor)) break;
    const tick = turns[i];
    if (!tick.actor || !tick.number || !eligible.has(tick.actor)) continue;
    const effects = {...state, cursor};
    delete effects.retcon;
    return {...draft, effects, active_turn_entity_id:tick.actor, round:tick.number};
  }
}
