import { useEffect, useRef, useState, type FormEvent } from "react";

import { changeLooseEnd, type ScenePinTarget } from "./looseEndsApi";
import {
  listIdeaCues, pinIdeaCue, suggestOpportunities, unpinIdeaCue, type IdeaCue,
  type Suggestions,
} from "./opportunitiesApi";

import "./opportunities.css";

export function OpportunitiesPanel({ worldId, scene, sourceRevision, onOpenThread, onTracked }: {
  worldId: string;
  onOpenThread?: (id: string) => void;
  onTracked?: () => void;
} & ({ scene?: undefined; sourceRevision?: undefined }
  | { scene: ScenePinTarget; sourceRevision: string | number | null })) {
  const [focus, setFocus] = useState("");
  const [generated, setGenerated] = useState<(Suggestions & { ids: string[]; revision?: string | number })>();
  const result = generated?.revision === sourceRevision ? generated : undefined;
  const savingScene = sourceRevision === null;
  const [cues, setCues] = useState<IdeaCue[]>();
  const [cueError, setCueError] = useState("");
  const [cueAttempt, setCueAttempt] = useState(0);
  const [tracked, setTracked] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const request = useRef<AbortController | null>(null);
  const suggestionRequest = useRef<AbortController | null>(null);
  const cueRead = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!scene) return;
    const controller = new AbortController();
    cueRead.current = controller;
    setCueError("");
    void listIdeaCues(scene, controller.signal).then(items => {
      if (!controller.signal.aborted) setCues(items);
    }).catch(cause => {
      if (!controller.signal.aborted) setCueError(cause instanceof Error ? cause.message : "Could not load idea cues.");
    });
    return () => controller.abort();
  }, [scene, cueAttempt]);

  useEffect(() => () => request.current?.abort(), []);

  useEffect(() => {
    const pending = suggestionRequest.current;
    if (!pending) return;
    pending.abort();
    suggestionRequest.current = null;
    if (request.current === pending) {
      request.current = null;
      setBusy("");
    }
  }, [sourceRevision]);

  async function run(label: string, perform: (signal: AbortSignal) => Promise<void>, suggesting = false) {
    if (savingScene || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    if (suggesting) suggestionRequest.current = controller;
    setBusy(label);
    setError("");
    setNotice("");
    try {
      await perform(controller.signal);
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Could not complete the request.");
    } finally {
      if (suggestionRequest.current === controller) suggestionRequest.current = null;
      if (request.current === controller) {
        request.current = null;
        if (!controller.signal.aborted) setBusy("");
      }
    }
  }

  function find(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sourceRevision === null || request.current) return;
    const savedScene = scene && sourceRevision !== undefined ? { ...scene, sourceRevision } : undefined;
    setGenerated(undefined);
    void run("Looking for opportunities…", async signal => {
      const next = await suggestOpportunities(worldId, focus, savedScene, signal);
      if (!signal.aborted) setGenerated({
        ...next, revision: sourceRevision, ids: next.suggestions.map(() => crypto.randomUUID()),
      });
    }, true);
  }

  return <section className="loose-end-opportunities" aria-label={scene ? "Scene opportunities" : "Adventure opportunities"}>
    <h4>{scene ? "Scene opportunities" : "Adventure opportunities"}</h4>
    {scene && !cues && !cueError && <p role="status">Loading idea cues…</p>}
    {cueError && <p role="alert">{cueError} <button type="button" disabled={!!busy || savingScene}
      onClick={() => setCueAttempt(attempt => attempt + 1)}>Retry idea cues</button></p>}
    {!!cues?.length && <ul aria-label="Pinned ideas">
      {cues.map(cue => <li key={cue.cue_id}>
        <strong>{cue.title}</strong>
        <p>{cue.cue}</p>
        <button type="button" disabled={!!busy || savingScene} aria-label={"Unpin " + cue.title} onClick={() => {
          if (!scene) return;
          cueRead.current?.abort();
          void run("Removing cue…", async signal => {
            const items = await unpinIdeaCue(scene, cue.cue_id, signal);
            if (!signal.aborted) {
              setCues(items);
              setCueError("");
              setNotice("Idea unpinned.");
            }
          });
        }}>Unpin</button>
      </li>)}
    </ul>}
    <form onSubmit={find}>
      <label>{scene ? "What would help this scene? (optional)" : "What is coming up in Adventure?"}
        <textarea value={focus} onChange={event => setFocus(event.target.value)} rows={2}
          disabled={!!busy || savingScene} maxLength={6000} required={!scene} />
      </label>
      <button type="submit" className="loose-ends-primary" disabled={!!busy || savingScene || !scene && !focus.trim()}>Find opportunities</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {(busy || notice) && <p role="status">{busy || notice}</p>}
    {result && <>
      <p className="loose-ends-secondary">
        {result.scene_title && `Saved scene · ${result.scene_title} · `}
        {result.reviewed_recaps ? `${result.reviewed_recaps} reviewed recaps` : "No reviewed recap basis"}
      </p>
      {!result.suggestions.length && <p>No relevant opportunities in the available context.</p>}
      {result.suggestions.map((idea, index) => {
        const id = result.ids[index];
        const threadId = idea.tracked_thread_id ?? tracked[id];
        return <article key={id} className="loose-ends-finding">
          <h5>{idea.title}</h5>
          <dl>
            <dt>Why now</dt><dd>{idea.why_now}</dd>
            <dt>Prep idea</dt><dd>{idea.idea}</dd>
          </dl>
          {!!idea.evidence.length && <details>
            <summary>Recorded evidence · {idea.evidence.length}</summary>
            {idea.evidence.map(item => <figure key={item.work_revision_id + ":" + item.line}>
              <figcaption>{item.title} · Saved revision {item.revision_n} · Line {item.line}</figcaption>
              <blockquote>{item.excerpt}</blockquote>
            </figure>)}
          </details>}
          <div className="loose-ends-actions">
            {scene && <button type="button" disabled={!!busy || !!cues?.some(cue => cue.cue_id === id)}
              onClick={() => {
                cueRead.current?.abort();
                void run("Pinning idea…", async signal => {
                  const items = await pinIdeaCue(scene, {cue_id: id, title: idea.title, cue: idea.idea}, signal);
                  if (!signal.aborted) {
                    setCues(items);
                    setCueError("");
                    setNotice("Idea pinned to this card.");
                  }
                });
              }}>{cues?.some(cue => cue.cue_id === id) ? "Pinned to card" : "Pin idea to card"}</button>}
            {threadId ? (onOpenThread
              ? <button type="button" disabled={!!busy} onClick={() => onOpenThread(threadId)}>Open tracked record</button>
              : <span>Tracked in the ledger</span>)
              : <button type="button" disabled={!!busy} onClick={() => {
                void run("Tracking idea…", async signal => {
                  const saved = await changeLooseEnd(worldId, {action: "create", thread_id: id, title: idea.title,
                    description: idea.idea, actors: "", scope_label: ""}, signal);
                  if (!signal.aborted) {
                    setTracked(current => ({...current, [id]: saved.thread.thread_id}));
                    setNotice("Idea added to the ledger.");
                    onTracked?.();
                  }
                });
              }}>Track idea</button>}
          </div>
        </article>;
      })}
    </>}
  </section>;
}
