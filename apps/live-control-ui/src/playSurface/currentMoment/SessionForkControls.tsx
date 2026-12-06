import { useId, useRef, useState } from "react";
import type { PlaySessionFork } from "../../api/types";
import type { NativeRunbookSceneV2 } from "../runbook/nativeRunbookProjection";
import { interceptPrimaryNavigationClick } from "../../chrome/appNavigation";

export function SessionForkControls({ forks, scenes, currentScene, disabled, onEnter, onSave, keepHref }: {
  forks: readonly PlaySessionFork[];
  scenes: readonly NativeRunbookSceneV2[];
  currentScene: NativeRunbookSceneV2;
  disabled: boolean;
  onEnter: (fork: PlaySessionFork) => void;
  onSave: (fork: PlaySessionFork, enter: boolean, onSaved: () => void) => void;
  keepHref?: (fork: PlaySessionFork) => string;
}) {
  const heading = useId();
  const returnFocus = useRef(false);
  const formSection = useRef<HTMLElement>(null);
  const [creating, setCreating] = useState(false);
  const [title, setTitle] = useState("");
  const [cue, setCue] = useState("");
  const [rejoin, setRejoin] = useState("");
  const canSave = !disabled && title.trim() && (!rejoin || scenes.some(scene => scene.id === rejoin));
  const close = (restoreFocus: boolean) => {
    returnFocus.current = restoreFocus;
    setCreating(false);
    setTitle("");
    setCue("");
    setRejoin("");
  };
  const save = (enter: boolean) => {
    if (!canSave) return;
    onSave({
      fork_id: `fork:${crypto.randomUUID().replaceAll("-", "")}`,
      from_scene_id: currentScene.id,
      rejoin_scene_id: rejoin || null,
      title: title.trim(),
      cue: cue.trim(),
      visited: enter,
    }, enter, () => {
      const focused = document.activeElement;
      close(!enter && (focused === document.body || Boolean(formSection.current?.contains(focused))));
    });
  };
  const available = forks.filter(fork => fork.from_scene_id === currentScene.id);
  const canKeep = (fork: PlaySessionFork) => Boolean(fork.visited && fork.rejoin_scene_id && keepHref);
  const returned = forks.filter(fork => fork.rejoin_scene_id === currentScene.id && fork.from_scene_id !== currentScene.id && canKeep(fork));
  const keepLink = (fork: PlaySessionFork) => keepHref
    ? <a href={keepHref(fork)} onClick={interceptPrimaryNavigationClick}
      aria-label={`Keep ${fork.title} in adventure`}>Keep in adventure</a> : null;
  const addFork = <button type="button" className="play-add-session-fork"
    ref={button => {
      if (button && returnFocus.current) {
        returnFocus.current = false;
        if (button.disabled) formSection.current?.focus();
        else button.focus();
      }
    }}
    disabled={disabled || forks.length >= 64}
    onClick={() => setCreating(true)}>Add session fork</button>;
  if (!creating && !available.length && (disabled || !returned.length)) return addFork;

  return <section ref={formSection} tabIndex={-1} aria-labelledby={heading} className="play-session-forks">
    <h3 id={heading}>Session forks</h3>
    {available.map(fork => <section key={fork.fork_id}>
      <p><strong>{fork.title}</strong> · {fork.visited ? "Visited" : "Available"}</p>
      <p>{fork.rejoin_scene_id
        ? `Rejoins ${scenes.find(scene => scene.id === fork.rejoin_scene_id)?.title}`
        : "Rejoin scene undecided"}</p>
      <button type="button" disabled={disabled} onClick={() => onEnter(fork)}>Enter {fork.title}</button>
      {!disabled && canKeep(fork) ? keepLink(fork) : null}
    </section>)}
    {!disabled ? returned.map(fork => <section key={fork.fork_id}>
      <p><strong>{fork.title}</strong> · Visited</p>
      {keepLink(fork)}
    </section>) : null}
    {!creating ? addFork : <>
      <label>Fork title<input value={title} onChange={event => setTitle(event.target.value)} maxLength={120} disabled={disabled} autoFocus /></label>
      <label>GM cue<textarea value={cue} onChange={event => setCue(event.target.value)} maxLength={8000} disabled={disabled} /></label>
      <label>Rejoin prepared scene<select value={rejoin} onChange={event => setRejoin(event.target.value)} disabled={disabled}>
        <option value="">Decide during Play</option>
        {scenes.map(scene => <option value={scene.id} key={scene.id}>{scene.title}</option>)}
      </select></label>
      <button type="button" disabled={!canSave} onClick={() => save(false)}>Save for this session</button>
      <button type="button" disabled={!canSave} onClick={() => save(true)}>Save and enter</button>
      <button type="button" disabled={disabled} onClick={() => close(true)}>Cancel</button>
    </>}
  </section>;
}

export function SessionForkRejoin({ fork, scenes, disabled, onRejoin }: {
  fork: PlaySessionFork;
  scenes: readonly NativeRunbookSceneV2[];
  disabled: boolean;
  onRejoin: (scene: NativeRunbookSceneV2) => void;
}) {
  const [selection, setSelection] = useState("");
  const scene = scenes.find(entry => entry.id === (fork.rejoin_scene_id ?? selection));
  return <div className="play-session-forks">
    {fork.rejoin_scene_id === null ? <label>Rejoin prepared scene
      <select value={selection} disabled={disabled} onChange={event => setSelection(event.target.value)}>
        <option value="">Choose a prepared scene</option>
        {scenes.map(entry => <option value={entry.id} key={entry.id}>{entry.title}</option>)}
      </select>
    </label> : null}
    <button type="button" disabled={disabled || !scene} onClick={() => scene && onRejoin(scene)}>
      {scene ? `Rejoin ${scene.title}` : "Rejoin scene"}
    </button>
  </div>;
}
