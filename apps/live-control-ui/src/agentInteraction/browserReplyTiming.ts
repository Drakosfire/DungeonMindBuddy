import type { WorldAgentConversationHistoryTurn } from "../api/types";

type Surface = "build" | "plan" | "play";
type Phase = "send" | "request-dispatch" | "context-ready" | "first-reply-render"
  | "terminal-received" | "saved-reply-render" | "failure-render";

const phases: readonly Phase[] = ["send", "request-dispatch", "context-ready", "first-reply-render",
  "terminal-received", "saved-reply-render", "failure-render"];
const current = new Map<Surface, symbol>();

/** One local timing record per surface. Marks contain identity and elapsed time only. */
export class BrowserReplyTiming {
  private readonly owner = Symbol();
  private readonly recorded = new Set<Phase>();
  conversationId: string | null = null;
  idempotencyKey: string | null = null;
  correlation: Promise<string | null> | null = null;
  failure: string | null = null;

  constructor(readonly surface: Surface, readonly scopeKey: string, readonly turnId: string, sendAt: number) {
    current.set(surface, this.owner);
    for (const phase of phases) performance.clearMarks(this.name(phase));
    this.mark("send", sendAt);
  }

  private name(phase: Phase) {
    return `buddy-reply:${this.surface}:${phase}`;
  }

  needs(phase: Phase) {
    return current.get(this.surface) === this.owner && !this.recorded.has(phase);
  }

  mark(phase: Phase, startTime?: number, savedTurnId?: string) {
    if (!this.needs(phase)) return;
    this.recorded.add(phase);
    performance.mark(this.name(phase), {
      startTime,
      detail: { turnId: this.turnId, ...(savedTurnId ? { savedTurnId } : {}) },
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
