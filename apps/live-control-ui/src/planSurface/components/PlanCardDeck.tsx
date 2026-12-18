import { useState } from "react";
import { Contents, type OutlineControls, type ContentsEntry } from "../../shared/Contents";
import type { WorldPlanCardNode } from "./WorldPlanCardProjection";
import "./PlanCardDeck.css";

export function planSceneEntries(scenes: readonly WorldPlanCardNode[], nodes: readonly WorldPlanCardNode[]) {
  const beats = new Map(nodes.filter(node => node.kind === "beat").map(beat => [beat.id, beat.title]));
  const firstSceneByBeat = new Map<string, WorldPlanCardNode>();
  const entries = scenes.map(scene => {
    const { id, title, parentId, bodyText, bodyContent } = scene;
    const paths: NonNullable<ContentsEntry["paths"]>[number][] = [];
    if (parentId && beats.has(parentId) && !firstSceneByBeat.has(parentId)) firstSceneByBeat.set(parentId, scene);
    return { id, title, bodyText, bodyContent, paths, groupId: parentId ?? undefined, groupTitle: beats.get(parentId ?? "") };
  });
  const byId = new Map(entries.map(entry => [entry.id, entry]));
  for (const choice of nodes) {
    if (choice.kind !== "choice") continue;
    const sourceId = choice.sceneId || firstSceneByBeat.get(choice.parentId ?? "")?.id;
    const source = sourceId && byId.get(sourceId);
    if (!source) continue;
    for (const option of choice.children) {
      for (const targetId of option.activates ?? []) {
        const destination = byId.get(targetId) ?? firstSceneByBeat.get(targetId);
        if (!destination) continue;
        const beatTitle = beats.get(targetId);
        source.paths.push({ optionId: option.id, targetId, label: option.title, sceneId: destination.id,
          sceneTitle: beatTitle ? `${beatTitle} (opens ${destination.title})` : destination.title });
      }
    }
  }
  return entries;
}

export function PlanCardDeck({ outline, entries, sceneId, onSelect, visible, onInsertOnPath, flowMemoryKey, onOpenFlowScene }: {
  outline?: OutlineControls;
  visible: boolean;
  flowMemoryKey?: string;
  onOpenFlowScene?: (id: string) => void;
  onInsertOnPath?: (optionId: string, targetId: string, title: string) => void;
  entries: readonly ContentsEntry[];
  sceneId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const [pending, setPending] = useState<NonNullable<ContentsEntry["paths"]>[number] | null>(null);
  const [error, setError] = useState("");

  return <>
    {pending && onInsertOnPath && <form className="plan-card-path-insert" aria-label="Insert scene on path" onSubmit={event => {
      event.preventDefault();
      const title = String(new FormData(event.currentTarget).get("sceneTitle") ?? "");
      try {
        onInsertOnPath(pending.optionId, pending.targetId, title);
        setPending(null);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Could not insert the scene.");
      }
    }}>
      <p>{pending.label} → {pending.sceneTitle}</p>
      <label>New scene title <input name="sceneTitle" required maxLength={120} autoFocus /></label>
      <button type="submit">Insert scene</button>
      <button type="button" onClick={() => setPending(null)}>Cancel</button>
      {error && <p role="alert">{error}</p>}
    </form>}
    <Contents outline={outline} flowMemoryKey={flowMemoryKey} onOpenFlowScene={onOpenFlowScene} visible={visible} selectedId={sceneId} onSelect={onSelect}
    onInsertOnPath={onInsertOnPath ? path => { setError(""); setPending(path); } : undefined}
    entries={entries} />
  </>;
}
