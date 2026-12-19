import type { WorldAgentConversationHistoryTurn } from "../api/types";
import { recoveryDocumentPoints } from "./recoveryStartupTiming";

type Surface = "build" | "plan" | "play";
export type BrowserReplyPhase = "send" | "request-dispatch" | "preparation-shown" | "preparation-ended" | "context-ready" | "first-reply-render"
  | "terminal-received" | "reply-validated" | "saved-reply-render" | "failure-render";
const sendSteps = ["working-context", "conversation-start", "committed-revision-request",
  "committed-revision-json", "committed-revision-verification", "authoring-capture", "recovery-envelope"] as const;
export type BrowserSendStep = typeof sendSteps[number];
type PlanRevisionReadStep = "committed-revision-request" | "committed-revision-json";
export type BrowserHistoryStep = "active-message-request" | "active-message-json" | "active-message-validation"
  | "message-projection" | "pending-correlation" | "exact-receipt-read" | "exact-receipt-verification"
  | "exact-receipt-request" | "exact-receipt-json" | "retry-context-request" | "retry-context-json" | "retry-context-validation"
  | "history-verification" | "history-reconciliation";
export type ObserveHistoryStep = (step: BrowserHistoryStep) => ((serverRequestId?: string) => void) | undefined;
export type ObservePlanRevisionStep = (step: PlanRevisionReadStep) => ((serverRequestId?: string) => void) | undefined;
export type ReplySendCheckpoint = readonly [entryKey: string, timeOrigin: number, sendAt: number];
export type ReplyRecoveryCandidate = {
  turnId: string;
  conversationId: string | null;
  checkpoint: unknown;
};

type BrowserInterval<Step> = {
  step: Step;
  startMs: number;
  endMs: number | null;
  serverRequestId?: string;
};

type HistoryOutcome = "completed" | "failed" | "aborted";
type HistoryRefresh = {
  number: number;
  startMs: number;
  endMs: number | null;
  outcome: HistoryOutcome | null;
  work: BrowserInterval<BrowserHistoryStep>[];
  omittedSteps: number;
};
type SavedReplySource = "active-messages" | "verified-history";
export type HistoryPublicationTiming = {
  owner: symbol;
  refresh: number;
  source: SavedReplySource;
  queuedMs: number;
};

const retainedHistoryRefreshes = 8;
const retainedHistorySteps = 24;
const maxReloadTimingLength = 4096;
const phases: readonly BrowserReplyPhase[] = ["send", "request-dispatch", "preparation-shown", "preparation-ended", "context-ready", "first-reply-render",
  "terminal-received", "reply-validated", "saved-reply-render", "failure-render"];
const current = new Map<Surface, symbol>();

function isReadReceiptId(value: string | undefined): value is string {
  return value !== undefined && /^[a-f0-9]{32}$/.test(value);
}

function isElapsed(value: unknown, through: number): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= through;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function browserNavigation() {
  return (window as Window & { navigation?: {
    currentEntry?: { key: string } | null;
    activation?: { entry?: { key: string } | null } | null;
  } }).navigation;
}

/** One local timing record per surface. Marks contain identity and elapsed time only. */
export class BrowserReplyTiming {
  private readonly owner = Symbol();
  private readonly recorded = new Set<BrowserReplyPhase>();
  private readonly priorMarks = new Map<BrowserReplyPhase, number>();
  private readonly sendWork = new Map<BrowserSendStep, BrowserInterval<BrowserSendStep>>();
  private readonly historyRefreshes: HistoryRefresh[] = [];
  private historyRefreshCount = 0;
  private activeMessageRequests = 0;
  private savedPublication: (Omit<HistoryPublicationTiming, "owner"> & { committedMs: number }) | null = null;
  private readonly pendingFrames = new WeakMap<HTMLElement, {
    conversationId: string | null;
    turn: WorldAgentConversationHistoryTurn & {idempotency_key: string};
    at: number;
  }>();
  private reloadCheckpoint?: ReplySendCheckpoint;
  private recoveryNavigation?: PerformanceNavigationTiming;
  private readonly recoveryPoints: [string, number][] = [];
  private recoveryStartupTimeline: [string, number][] | null = null;
  priorPageExitMs: number | null = null;
  conversationId: string | null = null;
  idempotencyKey: string | null = null;
  correlation: Promise<string | null> | null = null;
  failure: string | null = null;

  constructor(readonly surface: Surface, readonly scopeKey: string, readonly turnId: string,
    private readonly sendAt: number, readonly recovered = false) {
    current.set(surface, this.owner);
    for (const phase of phases) performance.clearMarks(this.name(phase));
    if (!recovered) this.mark("send", sendAt);
  }

  sendCheckpoint(): ReplySendCheckpoint | undefined {
    try {
      const key = browserNavigation()?.currentEntry?.key;
      if (key) {
        this.reloadCheckpoint = [key, performance.timeOrigin, this.sendAt];
        return this.reloadCheckpoint;
      }
    } catch {
      // The browser timing checkpoint is optional metadata on the product envelope.
    }
  }

  private reloadTimingKey() {
    return `dmb:reply-timing:v1:${this.surface}`;
  }

  // React can reattach this row with a fresh object while the correlation
  // digest resolves. Keep the first frame, but never authorize a match here.
  sampleSavedFrame(node: HTMLElement, turn: WorldAgentConversationHistoryTurn, conversationId: string | null, matched: boolean) {
    const now = performance.now();
    if (!("idempotency_key" in turn)) return now;
    const prior = this.pendingFrames.get(node);
    if (prior && prior.conversationId === conversationId && prior.turn.turn_id === turn.turn_id
      && prior.turn.idempotency_key === turn.idempotency_key && prior.turn.lifecycle_status === turn.lifecycle_status
      && prior.turn.assistant_text === turn.assistant_text) return prior.at;
    if (!matched) this.pendingFrames.set(node, {conversationId, turn, at: now});
    else this.pendingFrames.delete(node);
    return now;
  }

  private completed?: {conversationId: string; savedTurnId: string};

  markSaved(renderedAt: number, savedTurnId: string, conversationId: string | null) {
    if (!this.needs("saved-reply-render")) return;
    if (conversationId) this.completed = {conversationId, savedTurnId};
    this.mark("saved-reply-render", renderedAt, savedTurnId);
  }

  private retainCompleted({conversationId, savedTurnId}: {conversationId: string; savedTurnId: string}) {
    // A surface switch or the next send can discard this timing before pagehide.
    try {
      const values = this.elapsedFromSend()?.map(mark => mark.elapsedMs);
      if (values) window.sessionStorage.setItem(`dmb:completed-reply:v1:${this.surface}`,
        JSON.stringify({conversationId, savedTurnId, values}));
    } catch {
      // Diagnostics are optional when tab storage is unavailable.
    }
  }

  static completedMarks(surface: string | null, conversationId: string | null, savedTurnId: string) {
    if (!surface || !conversationId || !savedTurnId || !["plan", "play", "build"].includes(surface)) return null;
    try {
      const raw = window.sessionStorage.getItem(`dmb:completed-reply:v1:${surface}`);
      if (!raw || raw.length > maxReloadTimingLength) return null;
      const record: unknown = JSON.parse(raw);
      if (!isRecord(record) || record.conversationId !== conversationId || record.savedTurnId !== savedTurnId) return null;
      const values = record.values;
      if (!Array.isArray(values) || values.length !== phases.length || values[0] !== 0
        || values[phases.indexOf("saved-reply-render")] === null
        || !values.every(value => value === null || isElapsed(value, Number.MAX_SAFE_INTEGER))) return null;
      return phases.map((phase, i) => ({phase, elapsedMs: values[i] as number | null}));
    } catch {
      return null;
    }
  }

  retainBeforePageHide() {
    if (!this.reloadCheckpoint || !this.needs("saved-reply-render") || !this.needs("failure-render")) return;
    try {
      if (browserNavigation()?.currentEntry?.key !== this.reloadCheckpoint[0]) return;
      const pageExitMs = performance.now() - this.sendAt;
      const snapshot = JSON.stringify({
        checkpoint: this.reloadCheckpoint, turnId: this.turnId, scopeKey: this.scopeKey, pageExitMs,
        marks: this.elapsedFromSend(),
        sendWork: this.sendIntervals(),
      });
      if (snapshot.length <= maxReloadTimingLength) window.sessionStorage.setItem(this.reloadTimingKey(), snapshot);
    } catch {
      // Timing is optional if the browser cannot retain session metadata.
    }
  }

  private restorePriorPage(checkpoint: ReplySendCheckpoint) {
    try {
      const raw = window.sessionStorage.getItem(this.reloadTimingKey());
      if (!raw || raw.length > maxReloadTimingLength) return;
      const data: unknown = JSON.parse(raw);
      if (!isRecord(data) || data.turnId !== this.turnId || data.scopeKey !== this.scopeKey
        || !Array.isArray(data.checkpoint) || data.checkpoint.length !== checkpoint.length
        || !checkpoint.every((value, index) => (data.checkpoint as unknown[])[index] === value)
        || !isElapsed(data.pageExitMs, performance.now() - this.sendAt)
        || !Array.isArray(data.marks) || data.marks.length > phases.length
        || !Array.isArray(data.sendWork) || data.sendWork.length > sendSteps.length) return;
      this.priorPageExitMs = data.pageExitMs;
      for (const {phase, elapsedMs} of data.marks.filter(isRecord)) {
        if (phase === "send" || phase === "saved-reply-render" || phase === "failure-render"
          || !phases.includes(phase as BrowserReplyPhase) || !isElapsed(elapsedMs, data.pageExitMs)) continue;
        this.priorMarks.set(phase as BrowserReplyPhase, elapsedMs);
        this.recorded.add(phase as BrowserReplyPhase);
      }
      for (const row of data.sendWork.filter(isRecord)) {
        const {startMs, endMs, serverRequestId} = row;
        const step = row.step as BrowserSendStep;
        if (!sendSteps.includes(step) || !isElapsed(startMs, data.pageExitMs)
          || (endMs !== null && (!isElapsed(endMs, data.pageExitMs) || endMs < startMs))) continue;
        this.sendWork.set(step, {step, startMs, endMs,
          ...(step === "committed-revision-request" && endMs !== null
            && typeof serverRequestId === "string" && isReadReceiptId(serverRequestId) ? {serverRequestId} : {})});
      }
    } catch {
      // The existing Send clock and product recovery are independent of this snapshot.
    }
  }

  static resume(surface: Surface, scopeKey: string, candidates: readonly ReplyRecoveryCandidate[],
    pendingReadStartedAt?: number) {
    if (!candidates.length) return null;
    try {
      const navigation = performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming | undefined;
      // Startup may navigate within the new document before recovery loads.
      const key = browserNavigation()?.activation?.entry?.key;
      if (navigation?.type !== "reload" || !key) return null;
      const currentOrigin = performance.timeOrigin;
      let match: { candidate: ReplyRecoveryCandidate; sendAt: number; checkpoint: ReplySendCheckpoint } | null = null;
      for (const candidate of candidates) {
        if (!Array.isArray(candidate.checkpoint) || candidate.checkpoint.length !== 3) continue;
        const [entryKey, timeOrigin, sendAt] = candidate.checkpoint;
        if (entryKey !== key || !Number.isFinite(timeOrigin) || timeOrigin <= 0
          || !Number.isFinite(sendAt) || sendAt < 0 || timeOrigin + sendAt >= currentOrigin) continue;
        if (match) return null;
        match = {candidate, sendAt: (timeOrigin - currentOrigin) + sendAt, checkpoint: [entryKey, timeOrigin, sendAt]};
      }
      if (!match) return null;
      const timing = new BrowserReplyTiming(surface, scopeKey, match.candidate.turnId, match.sendAt, true);
      timing.conversationId = match.candidate.conversationId;
      timing.reloadCheckpoint = match.checkpoint;
      timing.restorePriorPage(match.checkpoint);
      timing.recoveryNavigation = navigation;
      if (pendingReadStartedAt !== undefined) timing.recoveryPoints.push(["Pending Send storage read started", pendingReadStartedAt]);
      timing.recoveryPoints.push(["Pending Send qualified for recovery", performance.now()]);
      return timing;
    } catch {
      return null;
    }
  }

  startSendWork(step: BrowserSendStep) {
    if (current.get(this.surface) !== this.owner || this.sendWork.has(step)) return undefined;
    const interval: BrowserInterval<BrowserSendStep> = {step, startMs: performance.now() - this.sendAt, endMs: null};
    this.sendWork.set(step, interval);
    return (serverRequestId?: string) => {
      if (current.get(this.surface) === this.owner && interval.endMs === null) {
        interval.endMs = performance.now() - this.sendAt;
        if (step === "committed-revision-request" && isReadReceiptId(serverRequestId)) {
          interval.serverRequestId = serverRequestId;
        }
      }
    };
  }

  sendIntervals() {
    return current.get(this.surface) === this.owner ? [...this.sendWork.values()] : [];
  }

  observeRecoveryPaneOpen() {
    if (this.recoveryNavigation && !this.recoveryStartupTimeline
      && !this.recoveryPoints.some(([label]) => label === "Buddy pane observed open")) {
      this.recoveryPoints.push(["Buddy pane observed open", performance.now()]);
    }
  }

  recoveryStartup() {
    return current.get(this.surface) === this.owner ? this.recoveryStartupTimeline : null;
  }

  startHistoryRefresh() {
    if (!this.needs("saved-reply-render") || !this.needs("failure-render")) return undefined;
    const refresh: HistoryRefresh = {number: ++this.historyRefreshCount, startMs: performance.now() - this.sendAt,
      endMs: null, outcome: null, work: [], omittedSteps: 0};
    if (this.historyRefreshes.length === retainedHistoryRefreshes) this.historyRefreshes.shift();
    this.historyRefreshes.push(refresh);
    const start: ObserveHistoryStep = step => {
      if (refresh.outcome || current.get(this.surface) !== this.owner) return undefined;
      if (step === "active-message-request") this.activeMessageRequests++;
      if (refresh.work.length === retainedHistorySteps) {
        refresh.omittedSteps++;
        return undefined;
      }
      const interval: BrowserInterval<BrowserHistoryStep> = {step, startMs: performance.now() - this.sendAt, endMs: null};
      refresh.work.push(interval);
      if (step === "active-message-request" && this.recoveryNavigation && !this.recoveryStartupTimeline) {
        const requestAt = interval.startMs + this.sendAt;
        const points = recoveryDocumentPoints(this.recoveryNavigation, requestAt);
        points.push(...this.recoveryPoints, ["First active-message request observed", requestAt]);
        this.recoveryStartupTimeline = points.sort((left, right) => left[1] - right[1])
          .map(([label, value]) => [label, value - this.sendAt]);
      }
      return serverRequestId => {
        if (refresh.outcome || interval.endMs !== null) return;
        interval.endMs = performance.now() - this.sendAt;
        if ((step === "active-message-request" || step === "exact-receipt-request" || step === "retry-context-request")
          && isReadReceiptId(serverRequestId)) {
          interval.serverRequestId = serverRequestId;
        }
      };
    };
    return {
      start,
      publication: (source: SavedReplySource): HistoryPublicationTiming => ({
        owner: this.owner, refresh: refresh.number, source, queuedMs: performance.now() - this.sendAt,
      }),
      finish: (outcome: HistoryOutcome) => {
        if (refresh.outcome) return;
        refresh.endMs = performance.now() - this.sendAt;
        refresh.outcome = outcome;
      },
    };
  }

  recordSavedPublication(publication: HistoryPublicationTiming | undefined, committedAt: number) {
    if (!publication || publication.owner !== this.owner || !this.needs("saved-reply-render")) return;
    this.savedPublication = {refresh: publication.refresh, source: publication.source,
      queuedMs: publication.queuedMs, committedMs: committedAt - this.sendAt};
  }

  historyDelivery() {
    if (current.get(this.surface) !== this.owner) return null;
    return {refreshes: this.historyRefreshes, omittedRefreshes: this.historyRefreshCount - this.historyRefreshes.length,
      activeMessageRequests: this.activeMessageRequests, saved: this.savedPublication};
  }

  private name(phase: BrowserReplyPhase) {
    return `buddy-reply:${this.surface}:${phase}`;
  }

  needs(phase: BrowserReplyPhase) {
    return current.get(this.surface) === this.owner && !this.recorded.has(phase);
  }

  mark(phase: BrowserReplyPhase, startTime?: number, savedTurnId?: string) {
    if (!this.needs(phase)) return;
    this.recorded.add(phase);
    performance.mark(this.name(phase), {
      startTime,
      detail: { turnId: this.turnId, ...(savedTurnId ? { savedTurnId } : {}) },
    });
    if (this.completed) this.retainCompleted(this.completed);
  }

  elapsedFromSend() {
    if (current.get(this.surface) !== this.owner) return null;
    const ownMark = (phase: BrowserReplyPhase) => performance
      .getEntriesByName(this.name(phase), "mark")
      .map(entry => entry as PerformanceMark)
      .find(entry => entry.detail?.turnId === this.turnId);
    const send = ownMark("send");
    if (!send && !this.recovered) return null;
    const sendAt = send?.startTime ?? this.sendAt;
    return phases.map(phase => {
      const mark = phase === "send" ? send : ownMark(phase);
      return { phase, elapsedMs: phase === "send" ? 0 : mark ? mark.startTime - sendAt : this.priorMarks.get(phase) ?? null };
    });
  }

  matchesSaved(turn: WorldAgentConversationHistoryTurn, conversationId: string | null) {
    if (this.recovered) {
      return Boolean(conversationId && (this.conversationId === null || conversationId === this.conversationId)
        && turn.provenance.surface_id === this.surface && this.idempotencyKey
        && "idempotency_key" in turn && turn.idempotency_key === this.idempotencyKey);
    }
    return Boolean(conversationId && conversationId === this.conversationId
      && turn.provenance.surface_id === this.surface
      && ("idempotency_key" in turn
        ? this.idempotencyKey && turn.idempotency_key === this.idempotencyKey
        : turn.turn_id === this.turnId));
  }
}
