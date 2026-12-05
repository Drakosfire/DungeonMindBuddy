import { useState } from "react";
import { Contents, type ContentsEntry } from "../../shared/Contents";
import type { WorldPlanCardNode } from "./WorldPlanCardProjection";
import "./PlanCardDeck.css";

export function planScenePaths(scenes: readonly WorldPlanCardNode[], nodes: readonly WorldPlanCardNode[]) {
  const scenesById = new Map(scenes.map(scene => [scene.id, scene]));
  const beats = nodes.filter(node => node.kind === "beat");
  const firstSceneByBeat = new Map(beats.map(beat => [beat.id, scenes.find(scene => scene.parentId === beat.id)]));
  const choices = nodes.filter(node => node.kind === "choice");
  return new Map(scenes.map(scene => {
    const sceneChoices = choices.filter(choice => choice.sceneId === scene.id ||
      (!choice.sceneId && firstSceneByBeat.get(choice.parentId ?? "")?.id === scene.id));
    const paths = sceneChoices.flatMap(choice => choice.children.flatMap(option => (option.activates ?? []).flatMap(targetId => {
      const destination = scenesById.get(targetId) ?? firstSceneByBeat.get(targetId);
      if (!destination) return [];
      const beatTitle = beats.find(beat => beat.id === targetId)?.title;
      return [{ optionId: option.id, targetId, label: option.title, sceneId: destination.id,
        sceneTitle: beatTitle ? `${beatTitle} (opens ${destination.title})` : destination.title }];
    })));
    return [scene.id, paths] as const;
  }));
}

export function PlanCardDeck({ scenes, nodes, sceneId, onSelect, visible, onInsertOnPath, flowMemoryKey, onOpenFlowScene }: {
  visible: boolean;
  flowMemoryKey?: string;
  onOpenFlowScene?: (id: string) => void;
  onInsertOnPath?: (optionId: string, targetId: string, title: string) => void;
  scenes: readonly WorldPlanCardNode[];
  nodes: readonly WorldPlanCardNode[];
  sceneId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const [pending, setPending] = useState<NonNullable<ContentsEntry["paths"]>[number] | null>(null);
  const [error, setError] = useState("");
  const beats = nodes.filter(node => node.kind === "beat");
  const paths = planScenePaths(scenes, nodes);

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
    <Contents flowMemoryKey={flowMemoryKey} onOpenFlowScene={onOpenFlowScene} visible={visible} selectedId={sceneId} onSelect={onSelect}
    onInsertOnPath={onInsertOnPath ? path => { setError(""); setPending(path); } : undefined}
    entries={scenes.map(scene => ({
      ...scene,
      paths: paths.get(scene.id),
      groupTitle: beats.find(beat => beat.id === scene.parentId)?.title,
    }))} />
  </>;
}
