import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import {
  advanceHistoryScan, latestHistoryScan, readHistoryScan, reviewHistoryScope, startHistoryScan, type CatalogRecap,
  type HistoricalEvidence, type HistoricalFinding, type HistoryScan, type HistoryScope,
} from "./historyScopeApi";

const statuses: Record<HistoricalFinding["status"], string> = {
  open: "Open at cutoff", partial: "Partly fulfilled", fulfilled: "Fulfilled", cancelled: "Cancelled",
  conflict: "Conflicting accounts", uncertain: "Uncertain",
};

const comparisonLabels = {
  incompatible: "Conflicting accounts", unresolved: "Possible conflict", compatible: "Compatible accounts",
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

export function HistoryDiscovery({ worldId, active, campaigns = [], advanced, reviewed, onScanFailed, onScanSettled }: {
  worldId: string;
  active: boolean;
  campaigns?: Array<[string, CatalogRecap[]]>;
  advanced?: ReactNode;
  reviewed?: { scope: HistoryScope; digest: string };
  onScanFailed?: () => void;
  onScanSettled?: () => void;
}) {
  const [scan, setScan] = useState<HistoryScan>();
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const task = useRef<AbortController | null>(null);
  const lookup = useRef<AbortController | null>(null);
  const startAttempt = useRef<{ id: string; basis: string } | null>(null);

  useLayoutEffect(() => {
    setScan(undefined);
    setError("");
    setBusy(false);
    return () => {
      task.current?.abort();
      task.current = null;
    };
  }, [worldId, active]);

  useEffect(() => {
    if (!active || task.current) return;
    const controller = new AbortController();
    lookup.current = controller;
    void latestHistoryScan(worldId, controller.signal).then(result => {
      if (!controller.signal.aborted) setScan(result ?? undefined);
    }).catch(cause => {
      if (!controller.signal.aborted) {
        setScan(undefined);
        setError(cause instanceof Error ? cause.message : "Could not load the historical scan.");
      }
    });
    return () => controller.abort();
  }, [worldId, active]);

  async function run(launch: (signal: AbortSignal) => Promise<HistoryScan>, advance = true) {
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
      if (advance && outcome.findings === null && !controller.signal.aborted) {
        outcome = await advanceHistoryScan(worldId, outcome.scan_id, controller.signal, progress => {
          if (!controller.signal.aborted) setScan(progress);
        });
        if (!controller.signal.aborted) setScan(outcome);
      }
    } catch (cause) {
      if (!controller.signal.aborted) {
        setScan(previous => previous && {
          ...previous, scope: {...previous.scope, boundary: null}, findings: null,
          progress: {...previous.progress, next_source: null, preview: null},
        });
        onScanFailed?.();
        setError(cause instanceof Error ? cause.message : "Could not advance the scan.");
      }
    } finally {
      if (task.current === controller) {
        task.current = null;
        setBusy(false);
        if (advance) onScanSettled?.();
      }
    }
  }

  function start(scope: HistoryScope, query: string, digest?: string) {
    if (task.current) return;
    setScan(undefined);
    void run(async signal => {
      const verified = digest ?? (await reviewHistoryScope(worldId, scope, signal)).review_digest;
      signal.throwIfAborted();
      const basis = JSON.stringify([scope, verified, query]);
      const id = startAttempt.current?.basis === basis ? startAttempt.current.id : crypto.randomUUID();
      startAttempt.current = { id, basis };
      return startHistoryScan(worldId, id, scope, verified, query, signal);
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (reviewed) start(reviewed.scope, question, reviewed.digest);
  }

  function openSaved(scanId: string, complete: boolean) {
    if (task.current) return;
    setScan(undefined);
    void run(signal => readHistoryScan(worldId, scanId, signal), !complete);
  }

  if (!campaigns.length && !advanced && !reviewed && !scan && !error) return null;
  return <section aria-label="Historical discovery" className="loose-ends-section loose-ends-discovery">
    {campaigns.map(([campaignId, recaps]) => {
      const scanned = recaps.filter(recap => recap.scanned).length;
      const needsScan = scanned < recaps.length;
      const saved = recaps[0].saved_scan;
      const savedLabel = saved?.complete ? "View findings" : "Resume scan";
      return <section className="loose-ends-section" key={campaignId} aria-label={`${campaignId} recaps`}>
        <h4>{campaignId}</h4>
        <p>{scanned} of {recaps.length} scanned</p>
        {(needsScan || saved) && <div className="loose-ends-actions">
          {needsScan && <button type="button" className="loose-ends-primary" disabled={busy}
            aria-label={campaigns.length > 1 ? `Scan recaps for ${campaignId}` : undefined}
            onClick={() => start({ campaigns: [{campaign_id: campaignId, first_session: 1,
              last_session: recaps[recaps.length - 1].session}], cutoff: null }, "")}>
            Scan recaps
          </button>}
          {saved && <button type="button" disabled={busy} aria-label={`${savedLabel} for ${campaignId}`}
            onClick={() => openSaved(saved.scan_id, saved.complete)}>{savedLabel}</button>}
        </div>}
        <details>
          <summary>Saved recaps</summary>
          <ul>{recaps.map(recap => <li key={recap.document_id}>
            Session {recap.session} · {recap.title} · {recap.scanned ? "Scanned" : "Needs scan"}
          </li>)}</ul>
        </details>
      </section>;
    })}
    {error && <p role="alert">{error}</p>}
    {busy && !scan && <p role="status">Preparing saved recaps…</p>}
    {scan && <>
      <h4>Scan results</h4>
      {scan.question && <p>Question · {scan.question}</p>}
      <p>{scan.scope.campaigns.map(({campaign, gaps}) => {
        const missing = gaps.reduce((total, gap) => total + gap.last_session - gap.first_session + 1, 0);
        return `${campaign.campaign_id} ${campaign.first_session}–${campaign.last_session}${missing ? ` (${missing} missing)` : ""}`;
      }).join(" · ")}</p>
      {scan.scope.boundary && <p>Through {scan.scope.boundary.title} · Saved revision {scan.scope.boundary.revision_n}
        {" · "}<q>{scan.scope.boundary.through}</q></p>}
      {scan.scope.excluded_final_recaps > 0 && <p>{scan.scope.excluded_final_recaps} unordered accounts held out at the final passage.</p>}
      <p role="status">
        Read {scan.progress.read} of {scan.progress.total} admitted recaps.
        {scan.progress.reused > 0 && ` Reused ${scan.progress.reused} saved recap reads.`}
        {busy && (scan.progress.next_source ? ` Reading ${scan.progress.next_source.title}…` : " Checking outcomes and conflicts. You can leave this view while Buddy works.")}
      </p>
      {scan.progress.preview && <aside>
        <h5>Provisional observation</h5><p>{scan.progress.preview.statement}</p>
        <Evidence label="Saved passage" items={scan.progress.preview.evidence} />
      </aside>}
      {scan.findings === null && !busy && <button type="button" onClick={() => void run(() => Promise.resolve(scan))}>Resume scan</button>}
      {scan.findings?.length === 0 && <p>{NO_FINDINGS}</p>}
      {scan.findings?.map((finding, index) => {
        const comparison = finding.comparison;
        const compared = new Set(
          [...(comparison?.first.evidence ?? []), ...(comparison?.second.evidence ?? [])]
            .map(item => item.work_revision_id + ":" + item.line),
        );
        const remaining = (items: HistoricalEvidence[]) =>
          items.filter(item => !compared.has(item.work_revision_id + ":" + item.line));
        return <article className="loose-ends-finding" key={index}>
          <h5>{finding.title}</h5>
          <p className="loose-ends-secondary">{comparison ? comparisonLabels[comparison.relation] : statuses[finding.status]}</p>
          <p>{finding.explanation}</p>
          {comparison && <section aria-label="Compared accounts">
            <p>{comparison.first.claim}</p>
            <Evidence label="First account" items={comparison.first.evidence} />
            <p>{comparison.second.claim}</p>
            <Evidence label="Second account" items={comparison.second.evidence} />
          </section>}
          <Evidence label="Source evidence" items={remaining(finding.evidence)} />
          <Evidence label="Later in-scope evidence" items={remaining(finding.later_evidence)} />
        </article>;
      })}
    </>}
    {(advanced || reviewed) && <details>
      <summary>Advanced scan</summary>
      {advanced}
      {reviewed && <form onSubmit={submit}>
        <label>Question for this scan (optional)<textarea value={question} rows={2} maxLength={6000} disabled={busy}
          onChange={event => setQuestion(event.target.value)} placeholder="Which promises were still open at this point?" /></label>
        <button type="submit" className="loose-ends-primary" disabled={busy}>Scan selected recaps</button>
      </form>}
    </details>}
  </section>;
}
