import { createPortal } from 'react-dom';
import { TraceVisible } from './BuddyTurnInspection';
import './BuddyEvidence.css';
import { type BrowserHistoryStep, type BrowserReplyPhase, BrowserReplyTiming, type BrowserSendStep } from '../../agentInteraction/browserReplyTiming';
import type { WorldAgentConversationHistoryTurn } from '../../api/types';
import { Fragment, createContext, useContext, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react';

export type TraceTab = 'evidence' | 'timeline' | 'prompt' | 'diagnostics';
export const TraceActionsContext = createContext<HTMLDivElement | null>(null);
export const TraceTabContext = createContext<TraceTab | null>(null);
export function TraceEvidence({ children }: { children: ReactNode }) {
  const tab = useContext(TraceTabContext);
  return <div hidden={tab !== null && tab !== 'evidence'}>{children}</div>;
}
export function TraceDiagnostics({ children }: { children: ReactNode }) {
  const tab = useContext(TraceTabContext);
  return <div hidden={tab !== null && tab !== 'diagnostics'}>{children}</div>;
}

const browserPhaseLabels: Record<BrowserReplyPhase, string> = {
  send: "Send handler",
  "request-dispatch": "Request dispatch",
  "preparation-shown": "Getting things ready first shown",
  "preparation-ended": "Getting things ready first cleared",
  "context-ready": "Context ready received",
  "first-reply-render": "First usable reply rendered",
  "terminal-received": "Terminal response received",
  "reply-validated": "Reply validated",
  "saved-reply-render": "Saved reply rendered",
  "failure-render": "Failure rendered",
};
const browserSendLabels: Record<BrowserSendStep, string> = {
  "working-context": "Capture working context",
  "conversation-start": "Start and verify conversation",
  "committed-revision-request": "Committed Plan revision request",
  "committed-revision-json": "Committed Plan revision body and JSON decoding",
  "committed-revision-verification": "Verify committed Plan revision and target",
  "authoring-capture": "Bind Plan authoring context",
  "recovery-envelope": "Save recovery request",
};
const browserHistoryLabels: Record<BrowserHistoryStep, string> = {
  "active-message-request": "Active messages request",
  "active-message-json": "Active messages body and JSON decoding",
  "active-message-validation": "Active messages validation",
  "message-projection": "Transcript message projection and validation",
  "pending-correlation": "Correlate pending requests",
  "exact-receipt-read": "Read exact saved receipt",
  "exact-receipt-request": "Full saved-history request",
  "exact-receipt-json": "Full saved-history body and JSON decoding",
  "retry-context-request": "Build retry-context request",
  "retry-context-json": "Retry-context body and JSON decoding",
  "retry-context-validation": "Validate retry context",
  "exact-receipt-verification": "Verify exact saved receipt",
  "history-verification": "Verify assembled history",
  "history-reconciliation": "Reconcile saved recovery state",
};

export function BrowserReplyDiagnostics({ open, timing, turn, conversationId }: {
  open: boolean;
  timing: BrowserReplyTiming | null;
  turn: WorldAgentConversationHistoryTurn;
  conversationId: string | null;
}) {
  const tab = useContext(TraceTabContext);
  if (!open || tab !== 'diagnostics') return null;
  const live = timing?.matchesSaved(turn, conversationId) ? timing : null;
  const elapsed = live ? live.elapsedFromSend() : turn.lifecycle_status === "completed"
    ? BrowserReplyTiming.completedMarks(turn.provenance.surface_id, conversationId, turn.turn_id) : null;
  if (!elapsed) return null;
  const sendIntervals = live?.sendIntervals() ?? [];
  const hasSendReceipt = sendIntervals.some(interval => interval.serverRequestId !== undefined);
  const delivery = live?.historyDelivery();
  const recoveryStartup = live?.recoveryStartup();
  return <section aria-label="Browser reply timing">
    <h4>Browser reply timing</h4>
    <p>{!live ? "Elapsed from Send in this tab before reload." : live.recovered
      ? "Elapsed from the original Send across this reload."
      : "Elapsed from the Send handler on this browser."} Render marks observe the reply DOM before paint.</p>
    {live && live.priorPageExitMs !== null && <p>Previous page exited {live.priorPageExitMs.toFixed(1)} ms from Send.</p>}
    <dl>{elapsed.map(({phase, elapsedMs}) => <div key={phase}>
      <dt>{browserPhaseLabels[phase]}</dt>
      <dd>{elapsedMs === null ? 'Unobserved' : `${elapsedMs.toFixed(1)} ms`}</dd>
    </div>)}</dl>
    {recoveryStartup && <table aria-label="Browser recovery startup">
      <thead><tr><th>Milestone</th><th>From original Send</th></tr></thead>
      <tbody>{recoveryStartup.map(([label, elapsedMs]) => <tr key={label}>
        <th scope="row">{label}</th><td>{elapsedMs.toFixed(1)} ms</td>
      </tr>)}</tbody>
    </table>}
    {sendIntervals.length > 0 && <table aria-label="Browser Send preparation">
      <thead><tr><th>Work</th><th>Start from Send</th><th>End from Send</th><th>Elapsed</th>
        {hasSendReceipt && <th>Server receipt</th>}</tr></thead>
      <tbody>{sendIntervals.map(({step, startMs, endMs, serverRequestId}) => <tr key={step}>
        <th scope="row">{browserSendLabels[step]}</th>
        <td>{startMs.toFixed(1)} ms</td>
        <td>{endMs === null ? 'Unobserved' : `${endMs.toFixed(1)} ms`}</td>
        <td>{endMs === null ? 'Unobserved' : `${(endMs - startMs).toFixed(1)} ms`}</td>
        {hasSendReceipt && <td>{serverRequestId}</td>}
      </tr>)}</tbody>
    </table>}
    {delivery && delivery.refreshes.length > 0 && <section aria-label="Browser saved reply delivery">
      <h5>Saved reply delivery</h5>
      {delivery.saved && <p>
        {delivery.saved.source === 'active-messages' ? 'Active message page' : 'Verified history'} from refresh {delivery.saved.refresh}.
        Publication queued at {delivery.saved.queuedMs.toFixed(1)} ms and committed to the reply DOM at {delivery.saved.committedMs.toFixed(1)} ms.
      </p>}
      <p>{delivery.activeMessageRequests} active message requests observed. {delivery.omittedRefreshes} earlier refreshes omitted.</p>
      <table aria-label="Browser history refreshes">
        <thead><tr><th>Refresh</th><th>Work</th><th>Start from Send</th><th>End from Send</th><th>Elapsed</th><th>Server receipt</th></tr></thead>
        <tbody>{delivery.refreshes.map(refresh => <HistoryRefreshRows key={refresh.number} refresh={refresh} />)}</tbody>
      </table>
    </section>}
  </section>;
}

function HistoryRefreshRows({ refresh }: {
  refresh: NonNullable<ReturnType<BrowserReplyTiming["historyDelivery"]>>["refreshes"][number];
}) {
  const end = (value: number | null) => value === null ? 'Unobserved' : `${value.toFixed(1)} ms`;
  const elapsed = (start: number, finish: number | null) => end(finish === null ? null : finish - start);
  return <>
    <tr>
      <th scope="row">{refresh.number}</th>
      <td>Refresh {refresh.outcome ?? 'pending'}{refresh.omittedSteps > 0 && `, ${refresh.omittedSteps} steps omitted`}</td>
      <td>{end(refresh.startMs)}</td><td>{end(refresh.endMs)}</td><td>{elapsed(refresh.startMs, refresh.endMs)}</td><td />
    </tr>
    {refresh.work.map(({step, startMs, endMs, serverRequestId}, index) => <tr key={index}>
      <td>{refresh.number}</td><th scope="row">{browserHistoryLabels[step]}</th>
      <td>{end(startMs)}</td><td>{end(endMs)}</td><td>{elapsed(startMs, endMs)}</td><td>{serverRequestId}</td>
    </tr>)}
  </>;
}

/** Fold the presentation without resetting the trace reader or its contents. */
export function TraceFold({ children }: { children: ReactNode }) {
  const id = useId();
  const [collapsed, setCollapsed] = useState(false);
  return <>
    <button type="button" className="buddy-context-trace__fold"
      aria-expanded={!collapsed} aria-controls={id} onClick={() => setCollapsed(value => !value)}>
      {collapsed ? 'Expand trace' : 'Collapse trace'}
    </button>
    <div id={id} hidden={collapsed}>{children}</div>
  </>;
}

function TraceWindow({children, close}: {children: ReactNode; close: () => void}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const node = ref.current!;
    if (node.showModal) node.showModal();
    else node.open = true;
    return () => node.close?.();
  }, []);
  return createPortal(<dialog ref={ref} className="reply-inspector" aria-label="Reply trace"
    onCancel={event => {event.preventDefault(); close();}}
    onKeyDown={event => {if (event.key === 'Escape') event.stopPropagation();}}>
    <button type="button" className="reply-inspector-close" aria-label="Close trace" onClick={close}>×</button>
    {children}
  </dialog>, document.body);
}

/** One disclosure for a reply. Saved text and independently owned actions never wait for it. */
export function ConversationReplyDetails({ id, modal = false, open, onOpenChange, loaded, load, sending = false, onTabChange, showSources = false, reviewLabel, initialTab = 'evidence', children }: {
  id: string; modal?: boolean; open: boolean; sending?: boolean; onOpenChange: (open: boolean, tab: TraceTab) => void; showSources?: boolean; reviewLabel?: string; initialTab?: TraceTab; onTabChange?: (tab: TraceTab) => void; children: ReactNode;
} & ({ loaded: true; load?: never } | {
  loaded: boolean; load: (signal: AbortSignal, disclose: boolean) => Promise<void>;
})) {
  // Send retires observations several times. Wait for settlement unless
  // the reader explicitly asks to inspect this reply during the request.
  const [inspectDuringSend, setInspectDuringSend] = useState(false);
  const previousOpen = useRef(open);
  useLayoutEffect(() => {
    if (!sending || !open) setInspectDuringSend(false);
    else if (!previousOpen.current) setInspectDuringSend(true);
    previousOpen.current = open;
  }, [sending, open]);
  const details = useRef<HTMLDetailsElement>(null);
  const [visible, setVisible] = useState(typeof IntersectionObserver === 'undefined');
  useLayoutEffect(() => {
    if (!open || !details.current || typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(entries => {
      if (entries.length) setVisible(entries[entries.length - 1].isIntersecting);
    });
    observer.observe(details.current);
    return () => observer.disconnect();
  }, [open]);
  const [actions, setActions] = useState<HTMLDivElement | null>(null);
  const strip = useRef<HTMLDivElement>(null);
  const anchor = useRef<{reader: HTMLElement; top: number; scroll: number; width: number; height: number} | null>(null);
  useLayoutEffect(() => {
    // The full cited answer above Trace can be taller than its preview.
    // Correct only the open, visible strip if the reader has stayed put.
    const before = anchor.current;
    anchor.current = null;
    const node = strip.current;
    if (!open || !node || (loaded && !before)) return;
    const reader = node.closest<HTMLElement>('.conversation-dock__messages');
    if (!reader) return;
    const bounds = reader.getBoundingClientRect();
    const rect = node.getBoundingClientRect();
    if (!rect.height) return;
    const top = rect.top - bounds.top;
    if (!loaded && rect.bottom > bounds.top && rect.top < bounds.bottom) {
      anchor.current = {reader, top, scroll: reader.scrollTop, width: bounds.width, height: bounds.height};
    } else if (loaded && before?.reader === reader && before.width === bounds.width
        && before.height === bounds.height && before.scroll === reader.scrollTop) {
      reader.scrollTop += top - before.top;
    }
  }, [open, loaded, id]);

  // A running World turn can finish before the first disclosure. Keep the
  // current default until the reader opens it, then preserve their place.
  const [selection, setTab] = useState<TraceTab | null>(load ? initialTab : null);
  const tab = selection ?? initialTab;
  function selectTab(next: TraceTab) {
    if (sending) setInspectDuringSend(true);
    setTab(next);
    onTabChange?.(next);
  }
  const tabs: [TraceTab, string][] = [['evidence', 'Evidence'], ['diagnostics', 'Inspector']];
  const tabId = useId();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  function inspect(disclose = false) {
    if (request.current || !load) return;
    const controller = new AbortController();
    request.current = controller;
    setBusy(true); setError(null);
    void load(controller.signal, disclose).catch(reason => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Reply details are unavailable.');
    }).finally(() => {
      if (!controller.signal.aborted) { request.current = null; setBusy(false); }
    });
  }

  useEffect(() => {
    if (loaded) setError(null);
    else if (open && !error) inspect();
  }, [open, loaded]);

  // Saved World replies need only the native disclosure. Legacy details load separately.
  const Fold = load ? TraceFold : Fragment;
  const content = <Fold>
    <div className="trace-navigation">
    <div ref={strip} role="tablist" aria-label="Trace sections" className="buddy-context-trace__tabs">
      {tabs.map(([key, label], index) => <button key={key} type="button" role="tab"
        id={`${tabId}-${key}`} aria-controls={`${tabId}-panel`} aria-selected={tab === key}
        tabIndex={tab === key ? 0 : -1} onClick={() => selectTab(key)}
        onKeyDown={event => {
          const next = event.key === 'ArrowRight' ? (index + 1) % tabs.length
            : event.key === 'ArrowLeft' ? (index + tabs.length - 1) % tabs.length
              : event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : -1;
          if (next >= 0) {
            event.preventDefault();
            selectTab(tabs[next][0]);
            event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus();
          }
        }}>{label}</button>)}
    </div>
    <div ref={setActions} className="trace-action-slot" />
    </div>
    <TraceActionsContext.Provider value={actions}>
    <TraceTabContext.Provider value={tab}>
      <div role="tabpanel" id={`${tabId}-panel`} aria-labelledby={`${tabId}-${tab}`}>
        <TraceVisible.Provider value={visible && (!sending || inspectDuringSend)}>{children}</TraceVisible.Provider>
      </div>
    </TraceTabContext.Provider>
    </TraceActionsContext.Provider>
    {open && busy && <p role="status">Loading reply details…</p>}
    {open && error && <div>
      <p role="alert">{error}</p><button type="button" onClick={() => inspect()}>Retry details</button>
    </div>}
    </Fold>;
  return <>
    {!open && !loaded && (showSources || reviewLabel) && <button type="button" disabled={busy} onClick={() => inspect(!reviewLabel)}>{reviewLabel??'Show citations'}</button>}
    {!open && busy && <p role="status">Loading reply sources…</p>}
    {!open && error && <p role="alert">{error}</p>}
    <details ref={details} id={id} className="world-plan-agent-conversation__turn-details" open={open} onToggle={event => {
      const next = event.currentTarget.open;
      if (next && selection === null) setTab(tab);
      onOpenChange(next, tab);
      if (next && !loaded && !busy && !error) inspect();
    }}>
    <summary>Trace</summary>
    {(load || open) && (modal
      ? <TraceWindow close={() => onOpenChange(false, tab)}>{content}</TraceWindow>
      : content)}
  </details></>;
}
