import { useState } from "react";
import { openSavedMechanicsVersion } from "../api/liveApi";
import { CombatSavedStatblock } from "../combat/CombatMechanicsInspection";
import type { OpenSavedMechanicsVersion } from "./revision/savedMechanicsRevisionTypes";
import { savedStatblockHref, type SavedStatblockTarget } from "./savedStatblockLocation";

export function InlineSavedStatblock({ target, label, worldId }: {
  target: SavedStatblockTarget;
  label: string;
  worldId: string;
}) {
  const [state, setState] = useState<"idle" | "loading" | "unavailable" | OpenSavedMechanicsVersion>("idle");
  if (target.worldId !== worldId) return <p>{label} · Statblock unavailable in this World.</p>;
  const load = async () => {
    setState("loading");
    try {
      setState(await openSavedMechanicsVersion(target.draftId, worldId, target.revisionId, target.sourceReviewId));
    } catch {
      setState("unavailable");
    }
  };
  return <details className="scene-card-statblock" onToggle={event => {
    if (event.currentTarget.open && state === "idle") void load();
  }}>
    <summary>Statblock · {label}</summary>
    {state === "loading" && <p role="status">Opening saved statblock…</p>}
    {state === "unavailable" && <p role="status">This saved revision is unavailable. <button type="button" onClick={() => void load()}>Retry</button></p>}
    {typeof state === "object" && <>
      <CombatSavedStatblock revision={state.resource} pdfPortrait={state.pdf_portrait} mode="embed" chrome="campaign" />
      <a href={savedStatblockHref(target)} target="_blank" rel="noopener noreferrer">Open full saved statblock</a>
    </>}
  </details>;
}
