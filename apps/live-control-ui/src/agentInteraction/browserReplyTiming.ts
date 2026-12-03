import type { WorldAgentConversationHistoryTurn } from "../api/types";

type Surface = "build" | "plan" | "play";
export type BrowserReplyPhase = "send" | "request-dispatch" | "context-ready" | "first-reply-render"
  | "terminal-received" | "reply-validated" | "saved-reply-render" | "failure-render";
type PlanRevisionReadStep = "committed-revision-request" | "committed-revision-json";
export type BrowserSendStep = "working-context" | "conversation-start" | PlanRevisionReadStep
  | "committed-revision-verification" | "authoring-capture" | "recovery-envelope";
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
const phases: readonly BrowserReplyPhase[] = ["send", "request-dispatch", "context-ready", "first-reply-render",
  "terminal-received", "reply-validated", "saved-reply-render", "failure-render"];
const current = new Map<Surface, symbol>();

function isReadReceiptId(value: string | undefined): value is string {
  return value !== undefined && /^[a-f0-9]{32}$/.test(value);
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
  private readonly sendWork = new Map<BrowserSendStep, BrowserInterval<BrowserSendStep>>();
  private readonly historyRefreshes: HistoryRefresh[] = [];
  private historyRefreshCount = 0;
  private activeMessageRequests = 0;
  private savedPublication: (Omit<HistoryPublicationTiming, "owner"> & { committedMs: number }) | null = null;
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
      if (key) return [key, performance.timeOrigin, this.sendAt];
    } catch {
      // The browser timing checkpoint is optional metadata on the product envelope.
    }
  }

  static resume(surface: Surface, scopeKey: string, candidates: readonly ReplyRecoveryCandidate[]) {
    if (!candidates.length) return null;
    try {
      const navigation = performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming | undefined;
      // Startup may navigate within the new document before recovery loads.
      const key = browserNavigation()?.activation?.entry?.key;
      if (navigation?.type !== "reload" || !key) return null;
      const currentOrigin = performance.timeOrigin;
      let match: { candidate: ReplyRecoveryCandidate; sendAt: number } | null = null;
      for (const candidate of candidates) {
        if (!Array.isArray(candidate.checkpoint) || candidate.checkpoint.length !== 3) continue;
        const [entryKey, timeOrigin, sendAt] = candidate.checkpoint;
        if (entryKey !== key || !Number.isFinite(timeOrigin) || timeOrigin <= 0
          || !Number.isFinite(sendAt) || sendAt < 0 || timeOrigin + sendAt >= currentOrigin) continue;
        if (match) return null;
        match = {candidate, sendAt: (timeOrigin - currentOrigin) + sendAt};
      }
      if (!match) return null;
      const timing = new BrowserReplyTiming(surface, scopeKey, match.candidate.turnId, match.sendAt, true);
      timing.conversationId = match.candidate.conversationId;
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
      return { phase, elapsedMs: phase === "send" ? 0 : mark ? mark.startTime - sendAt : null };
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
