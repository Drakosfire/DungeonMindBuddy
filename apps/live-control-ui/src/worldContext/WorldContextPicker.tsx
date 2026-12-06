import { useId, useRef, useState } from "react";
import type { InspectionPin } from "../api/nativeGraphInspection";
import { SurfaceContextSelect } from "../surfaceInteraction/contextHost";
import { NativeGraphInspection } from "../graphLens/NativeGraphInspection";
import { WORLD_CONTEXT_ROLES, type WorldContextRole } from "./worldContextReferences";

export function WorldContextPicker({ worldId, onAdd, collapsible = false }: {
  collapsible?: boolean;
  worldId: string;
  onAdd: (pin: InspectionPin, nodeId: string, label: string, role: WorldContextRole) => void;
}) {
  const [role, setRole] = useState<WorldContextRole>("Location");
  const [error, setError] = useState("");
  const [open, setOpen] = useState(!collapsible);
  const trigger = useRef<HTMLButtonElement>(null);
  const pickerId = useId();
  const close = () => {
    setError("");
    setOpen(false);
    trigger.current?.focus();
  };
  return <>
    {collapsible && <button type="button" ref={trigger} className="surface-context-action world-context-panel__picker-toggle"
      aria-label={open ? "Close World picker" : "Add World reference"}
      aria-expanded={open} aria-controls={open ? pickerId : undefined}
      onClick={() => { if (open) close(); else setOpen(true); }}>
      {open ? "×" : "+ Add"}
    </button>}
    {open && <section id={pickerId} className="world-context-panel__picker" aria-label="Add a World reference"
      onKeyDown={event => {
        if (!collapsible || event.key !== "Escape" || (event.target instanceof HTMLInputElement && event.target.value)) return;
        event.stopPropagation();
        close();
      }}>
      <div className="world-context-panel__picker-toolbar">
        <label>Show under <SurfaceContextSelect value={role} onChange={event => {
          const selected = WORLD_CONTEXT_ROLES.find(value => value === event.currentTarget.value);
          if (selected) setRole(selected);
        }}>
          {WORLD_CONTEXT_ROLES.map(value => <option key={value}>{value}</option>)}
        </SurfaceContextSelect></label>
      </div>
      <NativeGraphInspection worldId={worldId} compactPicker autoFocusSearch={collapsible} onChoose={(pin, nodeId, label) => {
        try {
          onAdd(pin, nodeId, label, role);
          if (collapsible) {
            close();
            return false;
          }
          setError("");
        } catch (cause) {
          setError(cause instanceof Error ? cause.message : "Could not add the World reference.");
        }
      }} />
      {error && <p role="alert">{error}</p>}
    </section>}
  </>;
}
