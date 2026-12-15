import type {
  NativeRunbookBeatV2,
  NativeRunbookChoiceV2,
  NativeRunbookOptionV2,
  NativeRunbookReadyV2,
  NativeRunbookSceneV2,
} from "../runbook/nativeRunbookProjection";
import type { AuthoredRelevance } from "../runbook/v2RuntimeProjection";

export type DecisionSelectionPlan =
  | { kind: "noop" }
  | { kind: "invalid" }
  | { kind: "write"; selections: Record<string, string> };

export type BranchRelevance = {
  targetId: string;
  title: string;
  relevance: AuthoredRelevance;
  destination?: NativeRunbookSceneV2;
};

export function operableDecisions(
  beat: NativeRunbookBeatV2,
  currentSceneId: string | null,
): NativeRunbookChoiceV2[] {
  if (currentSceneId == null) {
    return beat.choices.filter((choice) => choice.sceneId == null);
  }
  return beat.choices.filter(
    (choice) => choice.sceneId == null || choice.sceneId === currentSceneId,
  );
}

export function optionInChoice(
  choice: NativeRunbookChoiceV2,
  optionId: string,
): NativeRunbookOptionV2 | null {
  return choice.options.find((option) => option.id === optionId) ?? null;
}

export function selectedOptionForChoice(
  choice: NativeRunbookChoiceV2,
  selections: Readonly<Record<string, string>>,
): NativeRunbookOptionV2 | null {
  const selectedId = selections[choice.id];
  if (selectedId == null) return null;
  return optionInChoice(choice, selectedId);
}

export function planSelectOption(
  selections: Readonly<Record<string, string>>,
  choice: NativeRunbookChoiceV2,
  optionId: string,
): DecisionSelectionPlan {
  if (optionInChoice(choice, optionId) == null) return { kind: "invalid" };
  if (selections[choice.id] === optionId) return { kind: "noop" };
  return {
    kind: "write",
    selections: {
      ...selections,
      [choice.id]: optionId,
    },
  };
}

export function planClearSelection(
  selections: Readonly<Record<string, string>>,
  choice: NativeRunbookChoiceV2,
): DecisionSelectionPlan {
  if (selections[choice.id] == null) return { kind: "noop" };
  const next = { ...selections };
  delete next[choice.id];
  return { kind: "write", selections: next };
}

export function choiceBranchRelevance(
  deck: NativeRunbookReadyV2,
  choice: NativeRunbookChoiceV2,
  selectedOptionId: string | undefined,
): BranchRelevance[] {
  const optionIds = new Set(choice.options.map(option => option.id));
  const rows = new Map<string, BranchRelevance>();
  const activated = new Set<string>();
  for (const { option_id, target_id, effect } of deck.manifest.edges) {
    if (!optionIds.has(option_id)) continue;
    if (!rows.has(target_id)) rows.set(target_id, {
      targetId: target_id, title: target_id, relevance: deck.relevanceByTargetId[target_id] ?? "default",
    });
    if (option_id === selectedOptionId && effect === "activate") activated.add(target_id);
  }

  // Keep manifest order even when the destination appears earlier in the deck.
  const ordered = [...rows.values()];
  for (const beat of deck.beats) {
    if (!rows.size) break;
    const parent = rows.get(beat.id);
    if (parent) {
      parent.title = beat.title;
      if (activated.has(beat.id)) parent.destination = beat.scenes[0];
      rows.delete(beat.id);
    }
    for (const scene of beat.scenes) {
      if (!rows.size) break;
      const row = rows.get(scene.id);
      if (!row) continue;
      row.title = scene.title;
      if (activated.has(scene.id)) row.destination = scene;
      rows.delete(scene.id);
    }
  }
  return ordered;
}
