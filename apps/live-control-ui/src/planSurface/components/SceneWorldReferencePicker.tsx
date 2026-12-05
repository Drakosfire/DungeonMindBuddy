import { useState } from "react";
import type { InspectionPin } from "../../api/nativeGraphInspection";
import { NativeGraphInspection } from "../../graphLens/NativeGraphInspection";

export function SceneWorldReferencePicker({ worldId, onInsert, onCancel }: {
  worldId: string;
  onInsert: (pin: InspectionPin, nodeId: string, label: string) => void;
  onCancel: () => void;
}) {
  const [error, setError] = useState("");
  return <section className="plan-prepared-roll-form" aria-label="Insert World reference">
    <h2>Insert World reference</h2>
    <NativeGraphInspection worldId={worldId} selectionAction="Insert link" onChoose={(pin, nodeId, label) => {
      try {
        onInsert(pin, nodeId, label);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Could not insert the World reference.");
      }
    }} />
    {error && <p role="alert">{error}</p>}
    <button type="button" onClick={onCancel}>Cancel</button>
  </section>;
}
