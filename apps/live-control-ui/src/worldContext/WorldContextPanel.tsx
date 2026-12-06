import { useState, type ReactNode } from "react";
import type { JSONContent } from "@tiptap/core";
import { SurfaceContextAction } from "../surfaceInteraction/contextHost";
import { ReadOnlyBodyContent } from "../markdownReader/ReadOnlyBodyContent";
import { worldContextMaterial } from "./worldContextMedia";
import { WORLD_CONTEXT_ROLES, type WorldContextReference } from "./worldContextReferences";
import "./worldContextPanel.css";

export function WorldContextPanel({ title, references, onOpen, onRemove, controls, children, content, worldId }: {
  title: "Scene context" | "Plan context" | "Document context";
  references: readonly WorldContextReference[];
  onOpen: (nodeId: string, trigger: HTMLElement) => void;
  onRemove?: (reference: WorldContextReference) => void;
  controls?: ReactNode;
  content?: readonly JSONContent[];
  worldId?: string | null;
  children?: ReactNode;
}) {
  const [mapsOpen, setMapsOpen] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const { maps, sources } = worldContextMaterial(content ?? []);
  return (
    <aside className="world-context-panel" aria-label={title}>
      <h3>{title}</h3>
      {controls}
      {WORLD_CONTEXT_ROLES.map(role => {
        const entries = references.filter(reference => reference.role === role);
        if (!entries.length) return null;
        return <div key={role} className="world-context-panel__group">
          <h4>{role}</h4>
          <ul>
            {entries.map(entry => <li key={entry.nodeId}>
              <SurfaceContextAction aria-label={`Open ${entry.label} in the World viewer`} onClick={event => onOpen(entry.nodeId, event.currentTarget)}>{entry.label}</SurfaceContextAction>
              {onRemove && entry.explicit && <SurfaceContextAction aria-label={`Remove ${entry.label} from ${role.toLowerCase()}`}
                onClick={() => onRemove(entry)}>×</SurfaceContextAction>}
            </li>)}
          </ul>
        </div>;
      })}
      {maps.length > 0 && <details className="world-context-panel__group"
        onToggle={event => setMapsOpen(event.currentTarget.open)}>
        <summary>Maps</summary>
        {mapsOpen && <ReadOnlyBodyContent content={maps} sceneWorldId={worldId} />}
      </details>}
      {sources.length > 0 && <details className="world-context-panel__group"
        onToggle={event => setSourcesOpen(event.currentTarget.open)}>
        <summary>Source passages</summary>
        {sourcesOpen && <ReadOnlyBodyContent content={sources} sceneWorldId={worldId} />}
      </details>}
      {!references.length && !maps.length && !sources.length && <p>No World references yet.</p>}
      {children}
    </aside>
  );
}
