import { useState } from "react";
import type { InspectionPin } from "../api/nativeGraphInspection";
import { NativeGraphInspection } from "../graphLens/NativeGraphInspection";
import { WORLD_CONTEXT_ROLES, type WorldContextRole } from "./worldContextReferences";

export function WorldContextPicker({ worldId, onAdd }: {
  worldId: string;
  onAdd: (pin: InspectionPin, nodeId: string, label: string, role: WorldContextRole) => void;
}) {
  const [role, setRole] = useState<WorldContextRole>("Location");
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);
  return <>
    <button type="button" aria-expanded={open} onClick={() => { setError(""); setOpen(value => !value); }}>
      {open ? "Close World picker" : "Add World reference"}
    </button>
    {open && <section aria-label="Choose a World reference">
      <label>Show under <select value={role} onChange={event => {
        const selected = WORLD_CONTEXT_ROLES.find(value => value === event.currentTarget.value);
        if (selected) setRole(selected);
      }}>
        {WORLD_CONTEXT_ROLES.map(value => <option key={value}>{value}</option>)}
      </select></label>
      <NativeGraphInspection worldId={worldId} selectionAction="Insert link" onChoose={(pin, nodeId, label) => {
        try {
          onAdd(pin, nodeId, label, role);
          setError("");
          setOpen(false);
        } catch (cause) {
          setError(cause instanceof Error ? cause.message : "Could not add the World reference.");
        }
      }} />
      {error && <p role="alert">{error}</p>}
    </section>}
  </>;
}
