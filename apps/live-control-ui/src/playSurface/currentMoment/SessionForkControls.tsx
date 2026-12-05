import { useId, useState } from "react";
import type { PlaySessionFork } from "../../api/types";
import type { NativeRunbookSceneV2 } from "../runbook/nativeRunbookProjection";

export function SessionForkControls({ forks, scenes, currentScene, disabled, onEnter, onSave }: {
  forks: readonly PlaySessionFork[];
  scenes: readonly NativeRunbookSceneV2[];
  currentScene: NativeRunbookSceneV2;
  disabled: boolean;
  onEnter: (fork: PlaySessionFork) => void;
  onSave: (fork: PlaySessionFork, enter: boolean, onSaved: () => void) => void;
}) {
  const heading = useId();
  const [creating, setCreating] = useState(false);
  const [title, setTitle] = useState("");
  const [cue, setCue] = useState("");
  const [rejoin, setRejoin] = useState(currentScene.id);
  const canSave = !disabled && title.trim() && scenes.some(scene => scene.id === rejoin);
  const close = () => {
    setCreating(false);
    setTitle("");
    setCue("");
    setRejoin(currentScene.id);
  };
  const save = (enter: boolean) => {
    if (!canSave) return;
    onSave({
      fork_id: `fork:${crypto.randomUUID().replaceAll("-", "")}`,
      from_scene_id: currentScene.id,
      rejoin_scene_id: rejoin,
      title: title.trim(),
      cue: cue.trim(),
      visited: enter,
    }, enter, close);
  };
  const available = forks.filter(fork => fork.from_scene_id === currentScene.id);
  return <section aria-labelledby={heading} className="play-session-forks">
    <h3 id={heading}>Session forks</h3>
    {available.map(fork => <section key={fork.fork_id}>
      <p><strong>{fork.title}</strong> · {fork.visited ? "Visited" : "Available"}</p>
      <p>Rejoins {scenes.find(scene => scene.id === fork.rejoin_scene_id)?.title}</p>
      <button type="button" disabled={disabled} onClick={() => onEnter(fork)}>Enter {fork.title}</button>
    </section>)}
    {!creating ? <button type="button" disabled={disabled || forks.length >= 64} onClick={() => setCreating(true)}>Add session fork</button> : <>
      <label>Fork title<input value={title} onChange={event => setTitle(event.target.value)} maxLength={120} disabled={disabled} autoFocus /></label>
      <label>GM cue<textarea value={cue} onChange={event => setCue(event.target.value)} maxLength={8000} disabled={disabled} /></label>
      <label>Rejoin prepared scene<select value={rejoin} onChange={event => setRejoin(event.target.value)} disabled={disabled}>
        {scenes.map(scene => <option value={scene.id} key={scene.id}>{scene.title}</option>)}
      </select></label>
      <button type="button" disabled={!canSave} onClick={() => save(false)}>Save for this session</button>
      <button type="button" disabled={!canSave} onClick={() => save(true)}>Save and enter</button>
      <button type="button" disabled={disabled} onClick={close}>Cancel</button>
    </>}
  </section>;
}
