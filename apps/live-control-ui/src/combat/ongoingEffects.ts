/** Encounter-local identity is shared by ordered, side and spotlight combat. */
export interface EffectLinks {
  id: string;
  name: string;
  source_id: string;
  target_ids: string[];
  summon_ids: string[];
  owner_id: string | null;
  concentration: boolean;
}

export function validateEffectLinks(effects: readonly EffectLinks[], actors: ReadonlySet<string>) {
  const byId = new Map<string, EffectLinks>();
  const concentrating = new Set<string>();
  for (const effect of effects) {
    if (!effect.id.trim() || !effect.name.trim() || byId.has(effect.id)) {
      throw new Error('Each active effect needs a unique ID and a name.');
    }
    byId.set(effect.id, effect);
    if (!actors.has(effect.source_id)) throw new Error('Unknown effect source.');
    for (const ids of [effect.target_ids, effect.summon_ids]) {
      if (new Set(ids).size !== ids.length || ids.some(id => !actors.has(id))) {
        throw new Error('Check affected creatures and linked summons.');
      }
    }
    if (effect.concentration) {
      if (concentrating.has(effect.source_id)) throw new Error('Confirm concentration replacement.');
      concentrating.add(effect.source_id);
    }
  }
  const checked = new Set<string>();
  for (const effect of effects) {
    let current = effect;
    const path = new Set<string>();
    while (!checked.has(current.id)) {
      if (path.has(current.id)) throw new Error('An effect cannot depend on itself.');
      path.add(current.id);
      if (current.owner_id === null) break;
      const owner = byId.get(current.owner_id);
      if (!owner) throw new Error('Unknown owning effect.');
      current = owner;
    }
    for (const id of path) checked.add(id);
  }
}

/** Use the same result to preview and commit. Creatures never cascade. */
export function planEffectEnd<T extends EffectLinks>(effects: readonly T[], id: string) {
  if (!effects.some(effect => effect.id === id)) throw new Error('Effect is no longer active.');
  const children = new Map<string, string[]>();
  for (const effect of effects) {
    if (effect.owner_id === null) continue;
    const links = children.get(effect.owner_id) ?? [];
    links.push(effect.id);
    children.set(effect.owner_id, links);
  }
  const ending = new Set([id]);
  for (const parent of ending) {
    for (const child of children.get(parent) ?? []) ending.add(child);
  }
  const ended = effects.filter(effect => ending.has(effect.id));
  return {
    ended,
    remaining: effects.filter(effect => !ending.has(effect.id)),
    reviewSummons: [...new Set(ended.flatMap(effect => effect.summon_ids))],
  };
}

export interface EffectInstruction {
  action: 'damage' | 'healing' | 'save' | 'reminder';
  timing: 'start' | 'end' | 'round';
  whose: 'source' | 'target' | 'each' | 'round';
  instruction: string;
  amount: string;
  dc: number | null;
  ends_on_success: boolean;
}

export interface OngoingEffect extends EffectLinks {
  end_queued_for?: string;
  round_queued?: boolean;
  notes: string;
  rounds_left: number | null;
  instructions: EffectInstruction[];
}

export interface EffectPrompt {
  id: string;
  effect_id: string;
  actor_id: string;
  instruction_index: number | null;
  damage: number | null;
  dc: number | null;
  amount: string;
  instruction: string;
}

export interface EffectReceipt {
  id: string;
  effect_name: string;
  actor_name: string;
  instruction: string;
  result: 'applied' | 'skipped' | 'success' | 'failure' | 'ended';
  value: number | null;
}

export interface EncounterEffects {
  active: OngoingEffect[];
  pending: EffectPrompt[];
  recent: EffectReceipt[];
  review_summons: string[];
  cursor: number;
  processed: number;
}

/** Check relationships only after checking the generated JSON shape. */
export function validEffectState(draft: {effects?: EncounterEffects | null; entities: {id: string}[]}) {
  const state = draft.effects;
  if (state == null) return true;
  const actors = new Set(draft.entities.map(actor => actor.id));
  if (actors.size !== draft.entities.length) return false;
  try {
    validateEffectLinks(state.active, actors);
  } catch { return false; }
  if (state.cursor > state.processed || new Set(state.review_summons).size !== state.review_summons.length
      || state.review_summons.some(id => !actors.has(id))) return false;
  for (const effect of state.active) {
    if (effect.instructions.length && !effect.target_ids.length) return false;
    if (effect.instructions.some(step => (step.timing === 'round') !== (step.whose === 'round')
        || (step.ends_on_success && step.action !== 'save'))) return false;
  }
  const ids = [...state.recent, ...state.pending].map(item => item.id);
  if (ids.length !== new Set(ids).size) return false;
  return state.pending.every(row => {
    const parent = state.active.find(effect => effect.id === row.effect_id);
    if (!parent) return false;
    if (row.instruction_index === null) {
      return parent.concentration && row.actor_id === parent.source_id && row.damage !== null;
    }
    return row.instruction_index < parent.instructions.length
      && parent.target_ids.includes(row.actor_id) && row.damage === null;
  });
}
