import { useState } from "react";
import type { InspectionPin } from "../api/nativeGraphInspection";
import { SurfaceContextSelect } from "../surfaceInteraction/contextHost";
import { NativeGraphInspection } from "../graphLens/NativeGraphInspection";
import { WORLD_CONTEXT_ROLES, type WorldContextRole } from "./worldContextReferences";

export function WorldContextPicker({ worldId, onAdd }: {
  worldId: string;
  onAdd: (pin: InspectionPin, nodeId: string, label: string, role: WorldContextRole) => void;
}) {
  const [role, setRole] = useState<WorldContextRole>("Location");
  const [error, setError] = useState("");
  return (
    <section className="world-context-panel__picker" aria-label="Add a World reference">
      <div className="world-context-panel__picker-toolbar">
        <label>Show under <SurfaceContextSelect value={role} onChange={event => {
          const selected = WORLD_CONTEXT_ROLES.find(value => value === event.currentTarget.value);
          if (selected) setRole(selected);
        }}>
          {WORLD_CONTEXT_ROLES.map(value => <option key={value}>{value}</option>)}
        </SurfaceContextSelect></label>
      </div>
      <NativeGraphInspection worldId={worldId} compactPicker onChoose={(pin, nodeId, label) => {
        try {
          onAdd(pin, nodeId, label, role);
          setError("");
        } catch (cause) {
          setError(cause instanceof Error ? cause.message : "Could not add the World reference.");
        }
      }} />
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
