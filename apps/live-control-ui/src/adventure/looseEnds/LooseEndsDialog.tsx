import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";

import { LiveApiError } from "../../api/liveTransport";
import { decisionLabels, LooseEndForm, type Editor } from "./LooseEndForm";
import { HistoryScopePanel } from "./HistoryScopePanel";
import { RecapReviewPanel } from "./RecapReviewPanel";
import { OpportunitiesPanel } from "./OpportunitiesPanel";
import {
  changeLooseEnd, listLooseEnds, readLooseEnd, threadStatuses,
  type DecisionAction, type LedgerCommand, type Thread, type ThreadDetail, type ThreadStatus,
} from "./looseEndsApi";
import "./looseEnds.css";

const decisions: Record<ThreadStatus, DecisionAction[]> = {
  open: ["set_aside", "dismiss", "close"],
  parked: ["track", "dismiss", "close"],
  dismissed: ["reopen"],
  closed: ["reopen"],
  merged: [],
};

const historyLabels: Record<ThreadDetail["history"][number]["action"], string> = {
  create: "Created", edit: "Edited", track: "Tracking resumed", set_aside: "Set aside", dismiss: "Dismissed",
  close: "Closed", reopen: "Reopened", recap_review: "Reviewed recap", attach_evidence: "Attached evidence", split: "Split off", split_from: "Split from",
  merge: "Merged another record", merge_into: "Merged into another record",
};

function message(error: unknown) {
  return error instanceof Error ? error.message : "Try again.";
}

export default function LooseEndsDialog({ worldId, worldName, onClose }: {
  worldId: string; worldName: string; onClose: () => void;
}) {
  const titleId = useId();
  const modal = useRef<HTMLDialogElement>(null);
  const detailHeading = useRef<HTMLHeadingElement>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const commandRequest = useRef<AbortController | null>(null);
  const [threads, setThreads] = useState<Thread[] | null>(null);
  const [listVersion, refreshList] = useState(0);
  const [listError, setListError] = useState<string>();
  const [selected, setSelected] = useState<string>();
  const [detail, setDetail] = useState<ThreadDetail>();
  const [detailVersion, refreshDetail] = useState(0);
  const [detailError, setDetailError] = useState<string>();
  const [editor, setEditor] = useState<Editor>();
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saveError, setSaveError] = useState<{ message: string; stale: boolean }>();
  const [notice, setNotice] = useState("");
  const [view, setView] = useState<"ledger" | "coverage" | "opportunities" | "recaps">("ledger");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [scope, setScope] = useState("");

  useLayoutEffect(() => {
    const node = modal.current;
    node?.showModal();
    return () => node?.close();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setListError(undefined);
    void listLooseEnds(worldId, controller.signal).then(result => {
      if (!controller.signal.aborted) {
        setThreads(result);
        setScope(previous => result.some(item => item.scope_label === previous) ? previous : "");
      }
    }).catch(error => {
      if (!controller.signal.aborted) setListError(message(error));
    });
    return () => controller.abort();
  }, [worldId, listVersion]);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    void readLooseEnd(worldId, selected, controller.signal).then(result => {
      if (!controller.signal.aborted) setDetail(result);
    }).catch(error => {
      if (!controller.signal.aborted) setDetailError(message(error));
    });
    return () => controller.abort();
  }, [worldId, selected, detailVersion]);

  useEffect(() => () => commandRequest.current?.abort(), []);
  useLayoutEffect(() => {
    if (selected || editor?.kind === "create") detailHeading.current?.focus();
    else searchInput.current?.focus();
  }, [selected, editor?.kind, detail?.thread.thread_id]);

  function leaveEditor() {
    return !busy && (!dirty || window.confirm("Discard unsaved changes to this loose end?"));
  }

  function select(id?: string) {
    if (!leaveEditor()) return false;
    setEditor(undefined);
    setDirty(false);
    setSaveError(undefined);
    setNotice("");
    if (selected === id) return true;
    setDetail(undefined);
    setDetailError(undefined);
    setSelected(id);
    return true;
  }

  function edit(next: Editor) {
    if (!leaveEditor()) return;
    if (next.kind === "create") {
      setSelected(undefined);
      setDetail(undefined);
      setDetailError(undefined);
    }
    setNotice("");
    setSaveError(undefined);
    setEditor(next);
    setDirty(false);
  }

  async function save(command: LedgerCommand) {
    if (commandRequest.current) return;
    const controller = new AbortController();
    commandRequest.current = controller;
    setBusy(true);
    setSaveError(undefined);
    try {
      const result = await changeLooseEnd(worldId, command, controller.signal);
      if (controller.signal.aborted) return;
      setDetail(result);
      setSelected(result.thread.thread_id);
      setEditor(undefined);
      setDirty(false);
      setNotice(historyLabels[command.action] + ".");
      refreshList(value => value + 1);
    } catch (error) {
      if (!controller.signal.aborted) setSaveError({
        message: message(error), stale: error instanceof LiveApiError && error.status === 409,
      });
    } finally {
      commandRequest.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  function cancelForm() {
    if (!leaveEditor()) return;
    setEditor(undefined);
    setDirty(false);
    setSaveError(undefined);
  }

  function reloadDetail() {
    if (!leaveEditor()) return;
    setEditor(undefined);
    setDirty(false);
    setSaveError(undefined);
    setDetail(undefined);
    setDetailError(undefined);
    refreshDetail(value => value + 1);
    refreshList(value => value + 1);
  }

  const term = search.trim().toLocaleLowerCase();
  const scopes = [...new Set(threads?.map(item => item.scope_label).filter(Boolean))].sort();
  const visible = threads?.filter(item =>
    (!status || item.status === status) && (!scope || item.scope_label === scope) &&
    (!term || [item.title, item.description, item.actors, item.scope_label].some(value => value.toLocaleLowerCase().includes(term))));
  const thread = detail?.thread;
  const detailOpen = Boolean(selected || editor?.kind === "create");
  return <dialog ref={modal} className="loose-ends-dialog" aria-labelledby={titleId}
    onKeyDown={event => { if (event.key === "Escape") event.stopPropagation(); }}
    onCancel={event => { event.preventDefault(); if (leaveEditor()) onClose(); }}>
    <div className="loose-ends-chrome">
    <header className="loose-ends-header">
      <div><h2 id={titleId}>Loose ends</h2><p>{worldName} · GM only</p></div>
      <button type="button" className="loose-ends-exit" aria-label="Close ledger" onClick={() => { if (leaveEditor()) onClose(); }}>×</button>
    </header>
    <nav className="loose-ends-view" aria-label="Loose ends views">
      <button type="button" aria-pressed={view === "ledger"} onClick={() => setView("ledger")}>Ledger</button>
      <button type="button" aria-pressed={view === "coverage"} onClick={() => setView("coverage")}>Find loose ends</button>
      <button type="button" aria-pressed={view === "opportunities"} onClick={() => setView("opportunities")}>Opportunities</button>
      <button type="button" aria-pressed={view === "recaps"} onClick={() => setView("recaps")}>Recap review</button>
    </nav>
    </div>
    <HistoryScopePanel worldId={worldId} active={view === "coverage"} />
    {view === "opportunities" && <OpportunitiesPanel worldId={worldId} onTracked={() => refreshList(value => value + 1)} onOpenThread={id => {
      if (!select(id)) return;
      refreshList(value => value + 1);
      setView("ledger");
    }} />}
    {view === "recaps" && <RecapReviewPanel worldId={worldId} threads={threads ?? []}
      onReviewed={() => { refreshList(value => value + 1); refreshDetail(value => value + 1); }}
      onOpenThread={id => {
        if (!select(id)) return;
        refreshList(value => value + 1);
        setView("ledger");
      }} />}
    <div className="loose-ends-layout" hidden={view !== "ledger"} data-detail-open={detailOpen}>
      <section className="loose-ends-list" aria-label="World loose ends">
        <button type="button" className="loose-ends-primary" onClick={() => edit({ kind: "create", newId: crypto.randomUUID() })}>＋ New loose end</button>
        <label>Search<input type="search" ref={searchInput} value={search} onChange={event => setSearch(event.target.value)}
          placeholder="Actor, subject, or text" /></label>
        <div className="loose-ends-filters">
          <label>Status<select value={status} onChange={event => setStatus(event.target.value)}>
            <option value="">All statuses</option>
            {Object.entries(threadStatuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>
          <label>Scope<select value={scope} onChange={event => setScope(event.target.value)}>
            <option value="">All scopes</option>
            {scopes.map(value => <option key={value} value={value}>{value}</option>)}
          </select></label>
        </div>
        {listError && <p role="alert">{listError} <button type="button" onClick={() => refreshList(value => value + 1)}>Retry</button></p>}
        {!threads && !listError && <p role="status">Loading loose ends…</p>}
        {visible?.length === 0 && <p>{threads?.length ? "No loose ends match." : "No loose ends yet."}</p>}
        <ul>
          {visible?.map(item => <li key={item.thread_id}>
            <button type="button" aria-pressed={selected === item.thread_id} onClick={() => select(item.thread_id)}>
              <strong>{item.title}</strong>
              <small>{threadStatuses[item.status]}{item.scope_label && ` · ${item.scope_label}`}</small>
            </button>
          </li>)}
        </ul>
      </section>
      <section className="loose-ends-detail" aria-label="Loose end details">
        {detailOpen && <button type="button" className="loose-ends-back" onClick={() => select()}>← Back to list</button>}
        <h3 ref={detailHeading} tabIndex={-1}>{editor?.kind === "create" ? "New loose end" : thread?.title ?? "Loose end details"}</h3>
        {notice && <p role="status">{notice}</p>}
        {saveError && <p role="alert">{saveError.message} {saveError.stale && selected &&
          <button type="button" onClick={reloadDetail}>Reload record</button>}</p>}
        {detailError && <p role="alert">{detailError} <button type="button" onClick={reloadDetail}>Retry</button></p>}
        {!detailOpen && <p>Choose a loose end or create one.</p>}
        {selected && !thread && !detailError && <p role="status">Loading record…</p>}
        {editor ? <LooseEndForm key={"newId" in editor ? editor.newId : editor.kind} editor={editor} thread={thread} candidates={threads ?? []} busy={busy}
          onSave={save} onCancel={cancelForm} onDirty={() => setDirty(true)} /> : thread && detail && <>
          <p className="loose-ends-secondary">{threadStatuses[thread.status]}{thread.scope_label && ` · ${thread.scope_label}`}</p>
          {thread.description && <p className="loose-ends-prose">{thread.description}</p>}
          {thread.actors && <p>Actors: {thread.actors}</p>}
          {thread.status !== "merged" && <div className="loose-ends-actions">
            <button type="button" onClick={() => edit({ kind: "edit" })}>Edit</button>
            {decisions[thread.status].map(decision =>
              <button type="button" key={decision} onClick={() => edit({ kind: "decision", decision })}>{decisionLabels[decision]}</button>)}
          </div>}
          <section className="loose-ends-section" aria-label="Evidence">
            <h4>Evidence</h4>
            {detail.manual_evidence.map(item => <figure key={item.evidence_id}>
              <figcaption>{item.source_label} <span className="loose-ends-secondary">· GM-supplied excerpt</span></figcaption>
              <blockquote>{item.excerpt}</blockquote>
            </figure>)}
            {thread.status !== "merged" && <button type="button" onClick={() => edit({ kind: "attach_evidence" })}>＋ Attach evidence</button>}
          </section>
          {thread.status !== "merged" && <div className="loose-ends-actions">
            {["open", "parked"].includes(thread.status) && <button type="button" onClick={() =>
              edit({ kind: "split", newId: crypto.randomUUID() })}>Split</button>}
            {!!threads?.some(item => item.thread_id !== thread.thread_id && item.status !== "merged") &&
              <button type="button" onClick={() => edit({ kind: "merge" })}>Merge</button>}
          </div>}
          <section className="loose-ends-section" aria-label="Decision history">
            <h4>Decision history</h4>
            <ol>
              {[...detail.history].reverse().map(item => <li key={item.version}>
                <strong>{historyLabels[item.action]}</strong>{" "}
                <time dateTime={item.decided_at}>{new Date(item.decided_at).toLocaleString()}</time>
                {item.reason && <p className="loose-ends-prose">{item.reason}</p>}
                {item.related_thread_id && <button type="button" onClick={() => select(item.related_thread_id!)}>
                  {threads?.find(candidate => candidate.thread_id === item.related_thread_id)?.title ?? "Open related loose end"}
                </button>}
              </li>)}
            </ol>
          </section>
        </>}
      </section>
    </div>
  </dialog>;
}
