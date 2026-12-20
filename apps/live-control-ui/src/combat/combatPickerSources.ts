import type { WorldMechanicsAssociation } from '../api/worldMechanicsTypes';
import type { AcceptedCombatMechanicsChoice, CombatMechanicsSnapshot, CombatWorldIdentity } from './combatTypes';
import {
  listAcceptedCombatMechanics,
  previewAcceptedCombatMechanics,
  previewWorldCombatMechanics,
} from './combatApi';

export function stats(snapshot?: CombatMechanicsSnapshot | null) {
  const definition = snapshot?.resource.definition;
  const profiles = definition?.defenses?.armor_classes ?? [];
  const armor = (profiles.find((profile) => profile.default) ?? profiles[0])?.value;
  const points = definition?.vitality?.hit_points;
  const formula = points?.formula;
  const maximum =
    points?.method === 'fixed'
      ? points.fixed_value
      : points?.method === 'formula' && formula
        ? Math.floor((formula.count * (formula.die + 1)) / 2) + (formula.modifier ?? 0)
        : undefined;
  return { armor, maximum };
}

export async function savedChoices(worldId: string, current: () => boolean) {
  const choices = new Map<string, AcceptedCombatMechanicsChoice>();

  let offset = 0;
  while (true) {
    const page = await listAcceptedCombatMechanics(worldId, offset, 100);
    if (!current()) return;
    for (const choice of page.choices) choices.set(choice.draft_id, choice);
    if (page.nextOffset === null) break;
    if (page.nextOffset <= offset) throw new Error('Invalid statblock page');
    offset = page.nextOffset;
  }
  return [...choices.values()];
}

export async function linkedSheet(
  worldId: string,
  selected: CombatWorldIdentity,
  association: WorldMechanicsAssociation,
) {
  const result = await previewWorldCombatMechanics(worldId, {
    association_id: association.association_id,
    association_version: association.version,
    target: selected,
  });
  if (
    result.association_id !== association.association_id ||
    result.association_version !== association.version ||
    !Object.entries(selected).every(
      ([field, value]) => result.target[field as keyof CombatWorldIdentity] === value,
    )
  ) {
    throw new Error('Mechanics preview did not match the selected creature.');
  }
  return result;
}

export async function savedSheet(worldId: string, choice: AcceptedCombatMechanicsChoice) {
  const result = await previewAcceptedCombatMechanics(worldId, {
    draft_id: choice.draft_id,
    draft_version: choice.draft_version,
  });
  if (
    result.origin !== 'world_accepted_mechanics_v1' ||
    result.managed_world_id !== worldId ||
    result.draft_id !== choice.draft_id ||
    result.draft_version !== choice.draft_version
  ) {
    throw new Error('Mechanics preview did not match the selected saved draft.');
  }
  return result;
}
