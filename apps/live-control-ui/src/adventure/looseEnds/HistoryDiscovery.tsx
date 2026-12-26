import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  advanceHistoryScan, latestHistoryScan, startHistoryScan, type HistoricalEvidence, type HistoricalFinding,
  type HistoryScan, type HistoryScope,
} from "./historyScopeApi";

const statuses: Record<HistoricalFinding["status"], string> = {
  open: "Open at cutoff", partial: "Partly fulfilled", fulfilled: "Fulfilled", cancelled: "Cancelled",
  conflict: "Conflicting accounts", uncertain: "Uncertain",
};

function Evidence({ label, items }: { label: string; items: HistoricalEvidence[] }) {
  if (!items.length) return null;
  return <details>
    <summary>{label} · {items.length}</summary>
    {items.map(item => <figure key={item.work_revision_id + ":" + item.line}>
      <figcaption>{item.title} · Saved revision {item.revision_n} · Line {item.line}</figcaption>
      <blockquote className="loose-ends-prose">{item.excerpt}</blockquote>
    </figure>)}
  </details>;
}

const NO_FINDINGS = "The scan found no supported findings in this scope.";

export function HistoryDiscovery({ worldId, active, reviewed }: {
  worldId: string;
  active: boolean;
  reviewed?: { scope: HistoryScope; revisions: string[] };
}) {
  const [scan, setScan] = useState<HistoryScan>();
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const task = useRef<AbortController | null>(null);
  const lookup = useRef<AbortController | null>(null);
  const startAttempt = useRef<{ id: string; basis: string } | null>(null);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    lookup.current = controller;
    void latestHistoryScan(worldId, controller.signal).then(result => {
      if (!controller.signal.aborted && result) setScan(result);
    }).catch(cause => {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Could not load the historical scan.");
    });
    return () => controller.abort();
  }, [worldId, active]);

  useEffect(() => () => task.current?.abort(), []);

  async function run(launch: (signal: AbortSignal) => Promise<HistoryScan>) {
    if (task.current) return;
    lookup.current?.abort();
    const controller = new AbortController();
    task.current = controller;
    setBusy(true);
    setError("");
    try {
      let outcome = await launch(controller.signal);
      if (controller.signal.aborted) return;
      setScan(outcome);
      startAttempt.current = null;
      while (outcome.findings === null && !controller.signal.aborted) {
        outcome = await advanceHistoryScan(worldId, outcome.scan_id, controller.signal);
        if (!controller.signal.aborted) setScan(outcome);
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Could not advance the scan.");
    } finally {
      task.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!reviewed) return;
    const basis = JSON.stringify([reviewed, question]);
    const id = startAttempt.current?.basis === basis ? startAttempt.current.id : crypto.randomUUID();
    startAttempt.current = { id, basis };
    void run(signal => startHistoryScan(worldId, id, reviewed.scope, reviewed.revisions, question, signal));
  }

  if (!reviewed && !scan && !error) return null;
  return <section aria-label="Historical discovery" className="loose-ends-section loose-ends-discovery">
    <h4>Historical discovery</h4>
    {reviewed && <form onSubmit={submit}>
      <label>Question for this scan (optional)<textarea value={question} rows={2} maxLength={6000} disabled={busy}
        onChange={event => setQuestion(event.target.value)} placeholder="Which promises were still open at this point?" /></label>
      <button type="submit" className="loose-ends-primary" disabled={busy}>Analyze reviewed recaps</button>
    </form>}
    {error && <p role="alert">{error}</p>}
    {busy && !scan && <p role="status">Preparing the reviewed source revisions…</p>}
    {scan && <>
      {scan.question && <p>Question · {scan.question}</p>}
      <p>{scan.scope.campaigns.map(({campaign, gaps}) => {
        const missing = gaps.reduce((total, gap) => total + gap.last_session - gap.first_session + 1, 0);
        return `${campaign.campaign_id} ${campaign.first_session}–${campaign.last_session}${missing ? ` (${missing} missing)` : ""}`;
      }).join(" · ")}</p>
      {scan.scope.excluded_final_recaps > 0 && <p>{scan.scope.excluded_final_recaps} unordered accounts held out at the final passage.</p>}
      <p role="status">
        Read {scan.progress.read} of {scan.progress.total} admitted recaps.
        {busy && (scan.progress.next_source ? ` Reading ${scan.progress.next_source.title}…` : " Checking outcomes and conflicts…")}
      </p>
      {scan.findings === null && !busy && <button type="button" onClick={() => void run(() => Promise.resolve(scan))}>Resume scan</button>}
      {scan.findings?.length === 0 && <p>{NO_FINDINGS}</p>}
      {scan.findings?.map((finding, index) => <article className="loose-ends-finding" key={index}>
        <h5>{finding.title}</h5>
        <p className="loose-ends-secondary">{statuses[finding.status]}</p>
        <p>{finding.explanation}</p>
        <Evidence label="Source evidence" items={finding.evidence} />
        <Evidence label="Later in-scope evidence" items={finding.later_evidence} />
      </article>)}
    </>}
  </section>;
}
