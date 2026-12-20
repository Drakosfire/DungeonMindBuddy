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
