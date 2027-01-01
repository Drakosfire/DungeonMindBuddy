import { DirectionWizard, type Sample } from "./DirectionWizard";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { apiFetch } from "../api/liveTransport";
import { MarkdownEditorCore, blankPage } from "../tiptap/MarkdownEditorCore";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { markdownDraftIssues } from "../tiptap/markdown/semanticMarkdownSafety";
import { SurfaceNavbarIconButton } from "../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import "./direction.css";

type Revision = { work_revision_id: string; revision_n: number; markdown: string };
type Direction = {
  document: { world_id: string; object_revision: number };
  revision: Revision;
  enabled: boolean;
};

export function DirectionEditor({ world, close, sample, start = false }: { world: string; sample?: Sample; start?: boolean; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const path = "/api/live/worlds/" + encodeURIComponent(world) + "/creative-direction";
  const [saved, setSaved] = useState<Direction | null>();
  const [text, setText] = useState("");
  const [enabled, setEnabled] = useState(true);
  const [history, setHistory] = useState<Revision[]>();
  const [undo, setUndo] = useState<Direction>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [discard, setDiscard] = useState(false);
  const original = saved?.revision.markdown ?? "";
  const dirty = invalid || text !== original || enabled !== (saved?.enabled ?? true);
  const [application, applied] = useState(0);
  const [preview, setPreview] = useState<string>();
  const source = preview ?? original;
  const initial = useMemo(() => markdownToTiptapDoc(source), [source]);
  const raw = initial.diagnostics.length > 0 || tiptapJsonToSemanticMarkdown(initial.doc).trim() !== source.trim();

  useEffect(() => {
    const node = dialog.current!;
    node.showModal();
    const stop = new AbortController();
    apiFetch<Direction | null>(path, { signal: stop.signal, cache: "no-store" }).then(value => {
      if (stop.signal.aborted) return;
      if (value && value.document.world_id !== world) throw Error();
      setSaved(value);
      setText(value?.revision.markdown ?? "");
      setEnabled(value?.enabled ?? true);
    }).catch(() => { if (!stop.signal.aborted) setError("Couldn’t open Creative Direction. Close and try again."); });
    return () => { stop.abort(); node.close(); };
  }, [path, world]);

  useEffect(() => {
    if (!dirty && !busy) return;
    function guard(event: BeforeUnloadEvent) { event.preventDefault(); event.returnValue = true; }
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, [dirty, busy]);

  function exit() {
    if (!busy) dirty ? setDiscard(true) : close();
  }

  async function save(target?: Revision | "undo") {
    const undoing = target === "undo";
    const previous = undoing ? undo : undefined;
    const restore = undoing ? undefined : target;
    if (busy || saved === undefined || invalid || (target && dirty) || (undoing && !previous)) return;
    setDiscard(false);
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await apiFetch<Direction>(path, { method: "POST", cache: "no-store", body: JSON.stringify({
        expected_revision: saved?.document.object_revision ?? 0,
        markdown: previous?.revision.markdown ?? text,
        enabled: previous?.enabled ?? enabled,
        restore: restore?.work_revision_id,
      }) });
      if (result.document.world_id !== world) throw Error();
      if (result.document.object_revision !== saved?.document.object_revision) {
        setUndo(undoing ? undefined : saved ?? undefined);
      }
      setPreview(undefined);
      setSaved(result);
      setText(result.revision.markdown);
      setEnabled(result.enabled);
      setHistory(undefined);
      setDiscard(false);
      setMessage(undoing ? "Last save undone." : !restore ? "Saved." : result.revision.work_revision_id === saved?.revision.work_revision_id
        ? "This text is already current." : "Restored as a new revision.");
    } catch {
      setError("Couldn’t save. Your draft is here. Copy it before reopening to check for changes.");
    } finally { setBusy(false); }
  }

  async function revisions() {
    if (history) return setHistory(undefined);
    setBusy(true);
    setError("");
    try { setHistory(await apiFetch<Revision[]>(path + "/history", { cache: "no-store" })); }
    catch { setError("Couldn’t load revisions. Try again."); }
    finally { setBusy(false); }
  }

  return createPortal(<dialog className="direction-editor" ref={dialog} aria-labelledby="direction-title"
    onCancel={event => { event.preventDefault(); exit(); }}>
    <header><h2 id="direction-title">Creative Direction</h2>
      <button type="button" aria-label="Close" disabled={busy} onClick={exit}>×</button></header>
    {saved === undefined ? !error && <p>Opening…</p> : <>
      <p>How should this World feel? Describe its voice, give examples of names or tell Buddy what to avoid.</p>
      <div className="direction-controls">
        <label><input type="checkbox" checked={enabled} disabled={busy}
          onChange={e => setEnabled(e.target.checked)} /> Use in creative replies</label>
        <SurfaceNavbarIconButton icon="history" label="Revisions" showLabel aria-expanded={!!history}
          disabled={!saved || busy} onClick={revisions} />
        {undo && <SurfaceNavbarIconButton icon="reset" label="Undo" showLabel disabled={dirty || busy}
          onClick={() => save("undo")} />}
        <SurfaceNavbarIconButton icon="save" label="Save" showLabel disabled={busy || invalid || !dirty}
          onClick={() => save()} />
      </div>
      <DirectionWizard world={world} path={path} sample={sample} text={text} disabled={busy || invalid}
        setBusy={setBusy} start={start} apply={value => { setText(value); setPreview(value); applied(n => n + 1); setDiscard(false); }} />
      {history && <section aria-label="Revision history">{history.map(item =>
        <details key={item.work_revision_id}><summary>Revision {item.revision_n}
          {item.work_revision_id === saved?.revision.work_revision_id && " · Current"}</summary>
          <pre>{item.markdown}</pre>
          {item.work_revision_id !== saved?.revision.work_revision_id &&
            <button type="button" disabled={dirty || busy} onClick={() => save(item)}>Restore revision {item.revision_n}</button>}
        </details>)}</section>}
      {raw ? <textarea aria-label="Direction text" disabled={busy} value={text} onChange={e => setText(e.target.value)} /> :
        <MarkdownEditorCore key={application} documentKey={saved?.revision.work_revision_id ?? "new"} ariaLabel="Direction text"
          content={source ? initial.doc : blankPage} editable={!busy} className="direction-paper"
          onUpdate={(doc, _, meta) => {
            if (meta.programmatic) return;
            const issues = markdownDraftIssues(doc);
            setInvalid(!!issues.length);
            if (!issues.length) setText(tiptapJsonToSemanticMarkdown(doc));
          }} />}
      <small role="status">{invalid ? "Remove unsupported formatting before saving." : dirty ? "Unsaved changes" : message}</small>
    </>}
    {error && <p role="alert">{error}</p>}
    {discard && <footer>Discard unsaved changes?
      <button type="button" onClick={() => setDiscard(false)}>Keep editing</button>
      <button type="button" disabled={busy} onClick={close}>Discard</button></footer>}
  </dialog>, document.body);
}
