import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";

import { useHostedAuthStatus } from "../../auth/HostedAuthGate";
import { guestBuildActive } from "../../guestWorld/guestBuildSession";
import { useSelectedWorld } from "../../selectedWorld/SelectedWorldContext";
import { changeScenePin, listLooseEnds, listScenePins, type ScenePin, type ScenePinTarget, type Thread } from "./looseEndsApi";
import { OpportunitiesPanel } from "./OpportunitiesPanel";
import "./sceneLooseEndPins.css";

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Try again.";
}

type SceneRevision = string | number | null;

export function SceneLooseEndPins({ sourceRevision, ...target }: ScenePinTarget & { sourceRevision: SceneRevision }) {
  const auth = useHostedAuthStatus();
  const world = useSelectedWorld();
  if (world.kind !== "managed" || world.worldId !== target.worldId || guestBuildActive() || (auth.status !== "authenticated" && auth.status !== "local_operator")) return null;
  // Run edition changes still revalidate the scene and its cue list.
  const key = JSON.stringify([auth.subject, target.worldId, target.surface, target.workId, target.sceneId,
    target.surface === "run" ? sourceRevision : null]);
  return <ScenePinPanel key={key} target={target} sourceRevision={sourceRevision} />;
}

function ScenePinPanel({ target, sourceRevision }: { target: ScenePinTarget; sourceRevision: SceneRevision }) {
  const { worldId, surface, workId, sceneId } = target;
  const scene = useMemo(() => ({ worldId, surface, workId, sceneId }), [worldId, surface, workId, sceneId]);
  const savingScene = sourceRevision === null;
  const [pins, setPins] = useState<ScenePin[]>();
  const [threads, setThreads] = useState<Thread[]>();
  const [selecting, setSelecting] = useState(false);
  const [reload, setReload] = useState(0);
  const [pinError, setPinError] = useState("");
  const [pickerError, setPickerError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const mutation = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setPinError("");
    listScenePins({ worldId, surface, workId, sceneId }, controller.signal).then(result => {
      if (!controller.signal.aborted) setPins(result);
    }).catch(error => {
      if (!controller.signal.aborted) setPinError(errorMessage(error));
    });
    return () => controller.abort();
  }, [worldId, surface, workId, sceneId, reload]);

  useEffect(() => {
    if (!selecting) return;
    const controller = new AbortController();
    listLooseEnds(worldId, controller.signal).then(result => {
      if (!controller.signal.aborted) setThreads(result);
    }).catch(error => {
      if (!controller.signal.aborted) setPickerError(errorMessage(error));
    });
    return () => controller.abort();
  }, [worldId, selecting]);

  useEffect(() => () => mutation.current?.abort(), []);

  async function setPin(threadId: string, pinned: boolean, cue: string) {
    if (savingScene || mutation.current) return;
    const controller = new AbortController();
    mutation.current = controller;
    setBusy(true);
    setPinError("");
    setNotice("");
    try {
      const result = await changeScenePin(scene, threadId, pinned, cue, controller.signal);
      if (!controller.signal.aborted) {
        setPins(result);
        setSelecting(false);
        setNotice(pinned ? "Pinned to this card." : "Removed from this card.");
      }
    } catch (error) {
      if (!controller.signal.aborted) setPinError(errorMessage(error));
    } finally {
      mutation.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function openPicker() {
    setThreads(undefined);
    setPickerError("");
    setNotice("");
    setSelecting(true);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const id = data.get("thread_id");
    if (typeof id === "string" && id) void setPin(id, true, String(data.get("cue") || ""));
  }

  const available = threads?.filter(thread =>
    thread.status !== "merged" && !pins?.some(pin => pin.thread_id === thread.thread_id));

  return <aside className="world-context-panel loose-end-scene-pins" aria-label="Private loose end cues">
    <h3>Loose end cues</h3>
    {notice && <span className="sr-only" role="status">{notice}</span>}
    {pinError && <p role="alert">{pinError}
      {!pins && <button type="button" onClick={() => setReload(value => value + 1)}>Retry</button>}
    </p>}
    {!pins && !pinError && <p role="status">Loading cues…</p>}
    {!!pins?.length && <ul>
      {pins.map(pin => <li key={pin.thread_id}>
        <div><strong>{pin.title}</strong>{pin.cue && <p>{pin.cue}</p>}</div>
        <button type="button" aria-label={`Unpin ${pin.title}`} title="Remove from this card" disabled={busy || savingScene}
          onClick={() => void setPin(pin.thread_id, false, "")}>×</button>
      </li>)}
    </ul>}
    {pins && (selecting ? <form onSubmit={submit}>
      {pickerError && <p role="alert">{pickerError}</p>}
      {!threads && !pickerError && <p role="status">Loading loose ends…</p>}
      {available?.length === 0 && <p>No loose ends available to pin. Create one in the World ledger.</p>}
      {!!available?.length && <>
        <label>Loose end<select name="thread_id" required defaultValue="" disabled={busy || savingScene}>
          <option value="">Choose a loose end</option>
          {available.map(thread => <option key={thread.thread_id} value={thread.thread_id}>
            {thread.title}{thread.scope_label && ` · ${thread.scope_label}`}
          </option>)}
        </select></label>
        <label>Cue (optional)<textarea name="cue" rows={2} maxLength={300} disabled={busy || savingScene} /></label>
        <button type="submit" disabled={busy || savingScene}>Pin to card</button>
      </>}
      <button type="button" disabled={busy} onClick={() => setSelecting(false)}>Cancel</button>
    </form> : <button type="button" disabled={busy || savingScene} onClick={openPicker}>＋ Pin a loose end</button>)}
    {pins && <OpportunitiesPanel worldId={worldId} scene={scene} sourceRevision={sourceRevision} />}
  </aside>;
}
