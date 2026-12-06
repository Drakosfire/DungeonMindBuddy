import type { ReactNode } from "react";
import { WORLD_CONTEXT_ROLES, type WorldContextReference } from "./worldContextReferences";
import "./worldContextPanel.css";

export function WorldContextPanel({ title, references, onOpen, onRemove, controls, children }: {
  title: "Scene context" | "Document context";
  references: readonly WorldContextReference[];
  onOpen: (nodeId: string, trigger: HTMLElement) => void;
  onRemove?: (reference: WorldContextReference) => void;
  controls?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <aside className="world-context-panel" aria-label={title}>
      <h3>{title}</h3>
      {WORLD_CONTEXT_ROLES.map(role => {
        const entries = references.filter(reference => reference.role === role);
        if (!entries.length) return null;
        return <div key={role} className="world-context-panel__group">
          <h4>{role}</h4>
          <ul>
            {entries.map(entry => <li key={entry.nodeId}>
              <button type="button" aria-label={`Open ${entry.label} in the World viewer`} onClick={event => onOpen(entry.nodeId, event.currentTarget)}>{entry.label}</button>
              {onRemove && entry.explicit && <button type="button" aria-label={`Remove ${entry.label} from ${role.toLowerCase()}`}
                onClick={() => onRemove(entry)}>Remove</button>}
            </li>)}
          </ul>
        </div>;
      })}
      {!references.length && <p>No World references yet.</p>}
      {children}
      {controls}
    </aside>
  );
}
