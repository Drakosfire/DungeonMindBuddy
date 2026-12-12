// A projection of owner decisions for the composer. Never acquire context or
// grant permissions here. The operation owner rechecks the live target at use.
type Surface =
  | { kind: "build" | "play"; workWorld: string | undefined; preparing: boolean }
  | { kind: "plan"; scopeMatches: boolean; saving: boolean; reviewing: boolean;
      staleQuestion: boolean; proposal: boolean; editTargetReady: boolean };

const reasons = {
  world: "Verify the current World before sending.",
  work: "Current work is not ready for submission.",
  running: "A request is running.",
  recovery: "Resolve the saved request in Conversation options before sending another.",
  historyError: "Conversation history could not be checked.",
  history: "Checking saved conversation history.",
};

export function conversationAvailability(state: {
  world: string;
  verifiedWorld: string | null;
  surface: Surface;
  switching: boolean;
  running: boolean;
  recovering: boolean;
  history: "loading" | "failed" | "ready";
}) {
  const { surface } = state;
  const plan = surface.kind === "plan" ? surface : null;
  const workReady = surface.kind === "plan" ? surface.scopeMatches : surface.workWorld === state.world;
  const context = !state.verifiedWorld || state.verifiedWorld !== state.world ? "world"
    : !workReady ? "work" : null;
  const busy = state.running || (surface.kind !== "plan" && surface.preparing);
  const intentBusy = busy || !!context || !!(plan?.saving || plan?.reviewing);
  const occupied = context ?? (busy ? "running" : state.recovering ? "recovery"
    : state.switching || intentBusy ? "work" : null);
  const history = state.history === "ready" ? null
    : state.history === "failed" ? "historyError" : "history";
  const blocked = occupied ?? (plan?.proposal ? null : history);
  const questionReady = !occupied && !history && !plan?.staleQuestion;
  return {
    context, intentBusy, blocked,
    blockedReason: blocked && reasons[blocked],
    questionReady,
    sendReady: plan?.proposal ? !blocked && plan.editTargetReady : questionReady,
  };
}
