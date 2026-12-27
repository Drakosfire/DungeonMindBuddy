import { useEffect, useRef, useState, type FormEvent } from "react";

import { threadStatuses, type Thread } from "./looseEndsApi";
import {
  readRecapInbox, retryRecapReview, setRecapReview, submitRecapReview,
  type RecapCommand, type RecapInbox, type RecapReview, type RecapSuggestion,
} from "./recapReviewApi";

const kinds = {
  new: "New loose end", changed: "Changed", partial: "Partial outcome",
  resolved: "Possible resolution", conflict: "Conflicting accounts",
};

const reviewLabels = { track: "Tracked", link: "Linked", dismiss: "Dismissed" };

function ReviewForm({ suggestion, threads, busy, onSubmit }: {
  suggestion: RecapSuggestion;
  threads: Thread[];
  busy: boolean;
  onSubmit: (command: RecapCommand) => void;
}) {
  const available = threads.filter(thread => thread.status !== "merged");
  const matched = available.find(thread => thread.thread_id === suggestion.thread_id);
  const [action, setAction] = useState<RecapCommand["action"]>(
    suggestion.needs_refresh ? "dismiss" : matched ? "link" : suggestion.kind === "new" ? "track" : "dismiss",
  );
  const [linked, setLinked] = useState(matched?.thread_id ?? "");
  const selected = available.find(thread => thread.thread_id === linked);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const reason = String(form.get("reason") ?? "");
    if (action === "link" && selected) {
      onSubmit({ action, reason, thread_id: selected.thread_id, version: selected.version });
    } else if (action === "track") {
      onSubmit({
        action, reason, title: String(form.get("title")), description: String(form.get("description")),
        actors: String(form.get("actors")), scope_label: String(form.get("scope")),
      });
    } else if (action === "dismiss") {
      onSubmit({ action, reason });
    }
  }

  return <form className="loose-ends-recap-form" onSubmit={submit}>
    <label>Decision<select value={action} onChange={event => setAction(event.target.value as RecapCommand["action"])} disabled={busy}>
      {!suggestion.needs_refresh && <>
        <option value="track">Track as a new loose end</option>
        {available.length > 0 && <option value="link">Link to a ledger card</option>}
      </>}
      <option value="dismiss">Dismiss suggestion</option>
    </select></label>
    {action === "link" && <label>Ledger card<select required value={linked} disabled={busy}
      onChange={event => setLinked(event.target.value)}>
      <option value="">Choose a card</option>
      {available.map(thread => <option value={thread.thread_id} key={thread.thread_id}>
        {thread.title} · {threadStatuses[thread.status]}
      </option>)}
    </select></label>}
    {action === "track" && <>
      <label>Title<input name="title" defaultValue={suggestion.title} maxLength={300} required disabled={busy} /></label>
      <label>Description<textarea name="description" defaultValue={suggestion.explanation} maxLength={6000} disabled={busy} /></label>
      <label>Actors<input name="actors" maxLength={300} disabled={busy} /></label>
      <label>Scope<input name="scope" maxLength={300} disabled={busy} /></label>
    </>}
    <label>{action === "dismiss" ? "Reason or correction" : "Review note"}
      <textarea name="reason" maxLength={6000} required={action === "dismiss"} disabled={busy} />
    </label>
    <button type="submit" disabled={busy || (action === "link" && !selected)}>Save review</button>
  </form>;
}

function RecapCard({ recap, threads, enabled, busy, onRetry, onReview, onOpenThread }: {
  recap: RecapReview;
  threads: Thread[];
  enabled: boolean;
  busy: boolean;
  onRetry: () => void;
  onReview: (slot: number, command: RecapCommand) => void;
  onOpenThread: (threadId: string) => void;
}) {
  const { source } = recap;
  return <article className="loose-ends-recap-card">
    <h4>{source.title}</h4>
    <p className="loose-ends-secondary">{source.campaign_id} · Session {source.session} · Saved version {source.revision_n}</p>
    {recap.revised && <p>The saved recap was revised. Review the current evidence and any earlier GM decisions below.</p>}
    {recap.state === "pending" && <p>{enabled ? "Waiting for automatic review." : "Review is paused."}</p>}
    {recap.state === "failed" && <p>Buddy could not review this recap. {enabled &&
      <button type="button" disabled={busy} onClick={onRetry}>Retry review</button>}</p>}
    {recap.state === "ready" && recap.suggestions.length === 0 && <p>Buddy found no changes to review.</p>}
    {enabled && recap.suggestions.some(item => item.needs_refresh) &&
      <button type="button" disabled={busy} onClick={onRetry}>Refresh supporting evidence</button>}
    {recap.suggestions.map(item => <section key={item.slot} className="loose-ends-section">
      <h5>{item.title} · {kinds[item.kind]}</h5>
      {item.needs_refresh ? <p>A supporting recap changed. Inspect the current saved evidence before making a ledger decision.</p>
        : <p className="loose-ends-prose">{item.explanation}</p>}
      {item.evidence.length > 0 && <details>
        <summary>Saved recap evidence</summary>
        {item.evidence.map(anchor => <figure key={`${anchor.work_revision_id}:${anchor.line}`}>
          <figcaption>{anchor.title} · Session {anchor.session} · Version {anchor.revision_n} · Line {anchor.line}</figcaption>
          <blockquote>{anchor.excerpt}</blockquote>
        </figure>)}
      </details>}
      {item.review ? <p>
        {reviewLabels[item.review.action]}{item.review.reason && ` · ${item.review.reason}`}{" "}
        {item.review.thread_id && <button type="button" onClick={() => onOpenThread(item.review!.thread_id!)}>Open ledger card</button>}
      </p> : <details>
        <summary>Review suggestion</summary>
        <ReviewForm suggestion={item} threads={threads} busy={busy} onSubmit={command => onReview(item.slot, command)} />
      </details>}
    </section>)}
    {recap.previous_reviews.length > 0 && <details>
      <summary>Earlier GM reviews</summary>
      <ul>{recap.previous_reviews.map(({ revision_n, title, review }, index) =>
        <li key={index}>{title} · Version {revision_n} · {reviewLabels[review.action]}{review.reason && ` · ${review.reason}`}</li>)}</ul>
    </details>}
  </article>;
}

export function RecapReviewPanel({ worldId, threads, onReviewed, onOpenThread }: {
  worldId: string;
  threads: Thread[];
  onReviewed: () => void;
  onOpenThread: (threadId: string) => void;
}) {
  const [inbox, setInbox] = useState<RecapInbox>();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const write = useRef<AbortController | null>(null);
  const read = useRef<AbortController | null>(null);

  useEffect(() => () => write.current?.abort(), []);
  useEffect(() => {
    const load = () => {
      if (write.current) return;
      read.current?.abort();
      const controller = new AbortController();
      read.current = controller;
      void readRecapInbox(worldId, controller.signal).then(result => {
        if (!controller.signal.aborted) setInbox(result);
      }).catch((failure: unknown) => {
        if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Recap review is unavailable.");
      });
    };
    load();
    const timer = window.setInterval(load, 15000);
    return () => { window.clearInterval(timer); read.current?.abort(); };
  }, [worldId, refresh]);

  async function change(operation: (signal: AbortSignal) => Promise<RecapInbox>, notice: string) {
    if (write.current) return;
    read.current?.abort();
    const controller = new AbortController();
    write.current = controller;
    setBusy(true);
    setMessage("");
    setError("");
    try {
      const result = await operation(controller.signal);
      if (controller.signal.aborted) return;
      setInbox(result);
      setMessage(notice);
      onReviewed();
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "The review could not be saved.");
    } finally {
      write.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <section className="loose-ends-recap-review" aria-label="Saved recap review">
    <h3>Saved recap review</h3>
    {error && <p role="alert">{error} <button type="button" disabled={busy} onClick={() => {
      setError("");
      setRefresh(value => value + 1);
    }}>Refresh</button></p>}
    {message && <p role="status">{message}</p>}
    {inbox ? <>
      <p>{inbox.enabled ? "Buddy reviews new saved recaps in this World." :
        "Enable Buddy to review new saved recaps and compare them with earlier recaps and private ledger cards using the configured AI provider."}</p>
      <button type="button" disabled={busy} onClick={() => {
        void change(signal => setRecapReview(worldId, !inbox.enabled, signal),
          inbox.enabled ? "Automatic review paused." : "Automatic review enabled.");
      }}>{inbox.enabled ? "Pause automatic review" : "Enable automatic review"}</button>
      {inbox.recaps.map(recap => <RecapCard key={`${recap.work_id}:${recap.result_version}`} recap={recap} enabled={inbox.enabled}
        threads={threads} busy={busy} onOpenThread={onOpenThread} onRetry={() => {
          void change(signal => retryRecapReview(worldId, recap.work_id, signal), "Review queued.");
        }} onReview={(slot, command) => {
          void change(signal => submitRecapReview(worldId, recap.work_id, recap.result_version, slot, command, signal), "GM review saved.");
        }} />)}
    </> : !error && <p role="status">Loading saved recap review…</p>}
  </section>;
}
