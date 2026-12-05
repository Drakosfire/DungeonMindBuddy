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
  return <Contents visible={visible} selectedId={sceneId} onSelect={onSelect}
    entries={scenes.map(scene => ({ ...scene,
      paths: nodes.filter(node => node.kind === "choice" && node.sceneId === scene.id)
        .flatMap(choice => choice.children.flatMap(option => (option.activates ?? []).flatMap(sceneId => {
          const destination = scenesById.get(sceneId);
          return destination ? [{ optionId: option.id, label: option.title, sceneId, sceneTitle: destination.title }] : [];
        }))),
      groupTitle: nodes.find(node => node.kind === "beat" && node.id === scene.parentId)?.title,
    }))} />;
}
