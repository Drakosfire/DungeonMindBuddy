import { useEffect, useState } from "react";
import { CombatMechanicsInspection } from "./CombatMechanicsInspection";
import { previewRunEncounter, type EncounterPreview, type RunEncounterScope } from "./runEncountersApi";

type EncounterScope = RunEncounterScope & { worldId: string };
type PreviewState =
  | { status: "loading" }
  | { status: "ready"; preview: EncounterPreview }
  | { status: "unavailable"; message: string };

function CapturedEncounter({ worldId, runId, sceneId }: EncounterScope) {
  const [state, setState] = useState<PreviewState>({ status: "loading" });

  useEffect(() => {
    let active = true;
    previewRunEncounter(worldId, { runId, sceneId }).then(preview => {
      if (!active) return;
      if (preview.world_id !== worldId || preview.run_id !== runId || preview.scene_id !== sceneId) {
        throw new Error("The encounter preview belongs to a different scene.");
      }
      setState({ status: "ready", preview });
    }).catch((error: unknown) => {
      if (active) setState({ status: "unavailable",
        message: error instanceof Error ? error.message : "Encounter preview unavailable." });
    });
    return () => { active = false; };
  }, [worldId, runId, sceneId]);

  if (state.status === "loading") return <p role="status">Loading prepared encounter…</p>;
  if (state.status === "unavailable") return <p role="status">{state.message}</p>;

  const { preview } = state;
  return <>
    <h3>{preview.title}</h3>
    <ul aria-label="Prepared roster">
      {preview.actors.map(actor => <li key={actor.actor_id}>{actor.name}{"participation" in actor
        ? actor.participation === "out_of_action" && " · Out of action"
        : actor.waiting_to_enter && " · Waiting to enter"}</li>)}
    </ul>
    {preview.saved_mechanics?.map(snapshot =>
      <CombatMechanicsInspection key={snapshot.snapshot_digest} snapshot={snapshot} presentation="dialog" />)}
  </>;
}

export function InspectedSceneEncounter(scope: EncounterScope) {
  const [open, setOpen] = useState(false);
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Preview prepared encounter</summary>
    {open ? <CapturedEncounter {...scope} /> : null}
  </details>;
}
