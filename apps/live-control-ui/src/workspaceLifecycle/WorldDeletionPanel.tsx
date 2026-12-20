import { useEffect, useRef, useState } from "react";
import { canChangeWorld } from "../selectedWorld/worldChangeGuard";
import { impactLabels, retainedLabels } from "./worldDeletion";
import { pendingDeletions, reviewSelection, runDeletion, type Report, type SelectionReview } from "./worldDeletionWorkflow";

const messages = {
  not_started: "Deletion did not start. Review again to delete.",
  complete: "Deleted", finish_files: "World removed. File cleanup pending.",
  finish_local: "Local cleanup pending", recover_native: "Graph receipt pending",
  unknown: "No verified reply", unavailable: "Couldn’t verify deletion",
  skipped: "Skipped. Enable session storage and review again.",
};

function describe(subject: string, labels: Record<string, string>, values: Record<string, number>) {
  const counts = Object.entries(labels).filter(([key]) => values[key])
    .map(([key, label]) => label + " " + values[key].toLocaleString()).join(" · ");
  return counts ? subject + " · " + counts : subject;
}

export function WorldDeletionPanel({scope, selected, current, recovery, stageRecovery, busy, setBusy, cancel, applied}: {
  scope: string; selected: ReadonlyMap<string, string>; current?: string; recovery?: readonly string[];
  stageRecovery: () => void; busy: boolean; setBusy: (value: boolean) => void; cancel: () => void; applied: (report: Report) => void;
}) {
  const recovering = !!recovery;
  // Catalog labels can arrive during recovery. Only a new review owns a selection.
  const selection = recovering ? undefined : selected;
  const [review, setReview] = useState<SelectionReview>();
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(recovering);
  const controller = useRef<AbortController | null>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const running = useRef(false);
  useEffect(() => {
    const task = new AbortController();
    controller.current = task;
    title.current?.focus();
    if (selection) {
      void reviewSelection(selection, task.signal).then(value => {
        if (!task.signal.aborted) setReview(value);
      }).catch(() => {
        if (!task.signal.aborted) setError("Couldn’t verify this selection. Go back and review again.");
      });
    }
    return () => task.abort();
  }, [selection]);

  async function run() {
    const signal = controller.current?.signal;
    if (!signal || signal.aborted || running.current || (!retry && (!review || report))) return;
    if (!canChangeWorld()) {
      setError("Save your statblock review draft before continuing.");
      return;
    }
    running.current = true;
    setBusy(true);
    setError("");
    try {
      if (recovering && !report) stageRecovery();
      const targets = recovery ?? review!.worlds.map(w => w.world_id);
      await runDeletion(scope, retry ? undefined : review, targets, signal, results => {
        setReport(previous => new Map([...previous ?? [], ...results]));
        applied(results);
      });
      if (!signal.aborted) setRetry(pendingDeletions(scope).some(w => targets.includes(w.world_id)));
    } catch {
      if (!signal.aborted) {
        setError("Couldn’t verify recovery records. Check session storage and reopen the library.");
        setRetry(false);
        setReport(previous => previous ?? new Map());
      }
    } finally {
      running.current = false;
      if (!signal.aborted) {
        setBusy(false);
        requestAnimationFrame(() => title.current?.focus());
      }
    }
  }
  const names = new Map(selected);
  review?.worlds.forEach(w => names.set(w.world_id, w.name));
  const count = review?.worlds.length ?? 0;
  const worldCount = count === 1 ? "1 World" : `${count} Worlds`;
  const label = (id: string) => <><strong>{names.get(id) ?? id}</strong>
    {current === id && <small>Current</small>}{names.has(id) && <div>{id}</div>}</>;
  return <section aria-label="World deletion" className="world-library__review">
    <h3 tabIndex={-1} ref={title}>{report ? "Deletion results" : recovering ? "Check previous deletion" : "Review permanent deletion"}</h3>
    {error && <p role="alert">{error}</p>}
    {busy && <p role="status">{retry ? "Checking receipts…" : "Deleting Worlds…"}</p>}
    {report ? <ul aria-live="polite">{Array.from(report, ([id, state]) =>
      <li key={id}>{label(id)}<div>{messages[state]}</div></li>)}</ul>
      : recovering ? <><p>Check the original requests and finish pending cleanup. This won’t start a new deletion.</p>
        <ul>{recovery.map(id => <li key={id}>{label(id)}</li>)}</ul></>
      : review ? count > 0 && <>
        <p>Permanently delete {worldCount} and {count === 1 ? "its" : "their"} contents? This cannot be undone.</p>
        {review.worlds.some(w => w.world_id === current) && <p>Deleting the current World returns you to Home.</p>}
        <p><strong>Total impact</strong> · {describe(worldCount, impactLabels, review.totals)}</p>
        <ul>{review.worlds.map(w => <li key={w.world_id}>{label(w.world_id)}
          <div>{describe("Delete this World", impactLabels, w.affected)}</div>
          {Object.values(w.protected).some(Boolean) &&
            <div>{describe("Keep shared", retainedLabels, w.protected)}</div>}
        </li>)}</ul>
      </> : !error && <p role="status">Checking impact…</p>}
    {!!review?.unavailable.length && <>
      <h4>Excluded from deletion ({review.unavailable.length})</h4>
      <ul>{review.unavailable.map(id => <li key={id}>{label(id)}</li>)}</ul>
    </>}
    <footer>
      <button type="button" disabled={busy} onClick={cancel}>{report ? "Done" : "Cancel"}</button>
      {retry ? <button type="button" onClick={run} disabled={busy}>Check pending deletions</button>
        : !report && count > 0 && <button className="world-library__delete" type="button" disabled={busy} onClick={run}>
          Delete {worldCount} permanently
        </button>}
    </footer>
  </section>;
}
