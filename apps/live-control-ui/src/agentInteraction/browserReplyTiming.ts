import type { WorldAgentConversationHistoryTurn } from "../api/types";

type Surface = "build" | "plan" | "play";
export type BrowserReplyPhase = "send" | "request-dispatch" | "context-ready" | "first-reply-render"
  | "terminal-received" | "reply-validated" | "saved-reply-render" | "failure-render";
export type BrowserSendStep = "working-context" | "conversation-start" | "committed-revision"
  | "authoring-capture" | "recovery-envelope";

type BrowserSendInterval = {
  step: BrowserSendStep;
  startMs: number;
  endMs: number | null;
};

const phases: readonly BrowserReplyPhase[] = ["send", "request-dispatch", "context-ready", "first-reply-render",
  "terminal-received", "reply-validated", "saved-reply-render", "failure-render"];
const current = new Map<Surface, symbol>();

/** One local timing record per surface. Marks contain identity and elapsed time only. */
export class BrowserReplyTiming {
  private readonly owner = Symbol();
  private readonly recorded = new Set<BrowserReplyPhase>();
  private readonly sendWork = new Map<BrowserSendStep, BrowserSendInterval>();
  conversationId: string | null = null;
  idempotencyKey: string | null = null;
  correlation: Promise<string | null> | null = null;
  failure: string | null = null;

  constructor(readonly surface: Surface, readonly scopeKey: string, readonly turnId: string, private readonly sendAt: number) {
    current.set(surface, this.owner);
    for (const phase of phases) performance.clearMarks(this.name(phase));
    this.mark("send", sendAt);
  }

  startSendWork(step: BrowserSendStep) {
    if (current.get(this.surface) !== this.owner || this.sendWork.has(step)) return undefined;
    const interval: BrowserSendInterval = {step, startMs: performance.now() - this.sendAt, endMs: null};
    this.sendWork.set(step, interval);
    return () => {
      if (current.get(this.surface) === this.owner && interval.endMs === null) {
        interval.endMs = performance.now() - this.sendAt;
      }
    };
  }

  sendIntervals() {
    return current.get(this.surface) === this.owner ? [...this.sendWork.values()] : [];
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
    if (!send) return null;
    return phases.map(phase => {
      const mark = phase === "send" ? send : ownMark(phase);
      return { phase, elapsedMs: mark ? mark.startTime - send.startTime : null };
    });
  }

  matchesSaved(turn: WorldAgentConversationHistoryTurn, conversationId: string | null) {
    return Boolean(conversationId && conversationId === this.conversationId
      && turn.provenance.surface_id === this.surface
      && ("idempotency_key" in turn
        ? this.idempotencyKey && turn.idempotency_key === this.idempotencyKey
        : turn.turn_id === this.turnId));
  }
}
