import { useEffect, useState } from "react";
import { getWorldPlayRun } from "../../api/liveApi";
import type { PlaySessionFork } from "../../api/types";

export function KeepSessionForkPanel({ worldId, documentId, runId, forkId, scenes, disabledReason, onKeep }: {
  worldId: string;
  documentId: string;
  runId: string;
  forkId: string;
  scenes: readonly { id: string; title: string }[];
  disabledReason: string | null;
  onKeep: (fork: PlaySessionFork) => "added" | "already";
}) {
  const [fork, setFork] = useState<PlaySessionFork | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [dismissed, setDismissed] = useState(false);
  useEffect(() => {
    let cancelled = false;
    void getWorldPlayRun(runId,worldId).then(run=>{
      if (cancelled) return;
      const saved = run.progress.session_forks?.find(entry=>entry.fork_id===forkId);
      if (run.playable_artifact_id !== documentId || !saved?.visited || !saved.rejoin_scene_id) {
        setError("This Plan has no matching played fork with a saved rejoin scene.");
      } else {
        setFork(saved);
      }
    }).catch(()=>{
      if (!cancelled) setError("Could not open the session fork in this World.");
    });
    return () => { cancelled = true; };
  }, [worldId,documentId,runId,forkId]);
  const from = scenes.find(scene=>scene.id===fork?.from_scene_id);
  const rejoin = scenes.find(scene=>scene.id===fork?.rejoin_scene_id);
  const blocked = disabledReason ?? (fork && (!from || !rejoin)
    ? "The starting or rejoin scene is missing from the current Plan." : null);
  if (dismissed) return null;
  return <section aria-label="Keep in adventure">
    <h2>Keep in adventure</h2>
    {fork ? <>
      <p><strong>{fork.title}</strong></p>
      {fork.cue ? <p>{fork.cue}</p> : null}
      {from && rejoin ? <dl><dt>Leaves</dt><dd>{from.title}</dd><dt>Rejoins</dt><dd>{rejoin.title}</dd></dl> : null}
      {blocked && !status ? <p>{blocked}</p> : null}
      {status ? <p role="status">{status}</p> : <button type="button" disabled={Boolean(blocked)}
        onClick={()=>{
          try {
            const result=onKeep(fork);
            setError(null);
            setStatus(result==="added" ? "Fork added. Check the Plan’s save status before starting another session." : "This fork is already in the Plan.");
          } catch (cause) {
            setError(cause instanceof Error ? cause.message : "Could not keep this fork.");
          }
        }}>Add fork to Plan</button>}
    </> : !error ? <p role="status">Loading saved fork…</p> : null}
    {error ? <p role="alert">{error}</p> : null}
    <button type="button" onClick={()=>setDismissed(true)}>{status ? "Close" : "Cancel"}</button>
  </section>;
}
