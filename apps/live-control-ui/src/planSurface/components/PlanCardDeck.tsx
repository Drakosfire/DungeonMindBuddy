import { Contents } from "../../shared/Contents";
import type { WorldPlanCardNode } from "./WorldPlanCardProjection";
import "./PlanCardDeck.css";

export function PlanCardDeck({ scenes, nodes, sceneId, onSelect, visible }: {
  visible: boolean;
  scenes: readonly WorldPlanCardNode[];
  nodes: readonly WorldPlanCardNode[];
  sceneId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const scenesById = new Map(scenes.map(scene => [scene.id, scene]));
  const beats = nodes.filter(node => node.kind === "beat");
  const firstSceneByBeat = new Map(beats.map(beat => [beat.id, scenes.find(scene => scene.parentId === beat.id)]));
  const choices = nodes.filter(node => node.kind === "choice");

  return <Contents visible={visible} selectedId={sceneId} onSelect={onSelect}
    entries={scenes.map(scene => ({
      ...scene,
      paths: choices.filter(choice => choice.sceneId === scene.id ||
        (!choice.sceneId && firstSceneByBeat.get(choice.parentId ?? "")?.id === scene.id))
        .flatMap(choice => choice.children.flatMap(option => (option.activates ?? []).flatMap(targetId => {
          const destination = scenesById.get(targetId) ?? firstSceneByBeat.get(targetId);
          if (!destination) return [];
          const beatTitle = beats.find(beat => beat.id === targetId)?.title;
          return [{ optionId: option.id, targetId, label: option.title, sceneId: destination.id,
            sceneTitle: beatTitle ? `${beatTitle} (opens ${destination.title})` : destination.title }];
        }))),
      groupTitle: beats.find(beat => beat.id === scene.parentId)?.title,
    }))} />;
}
