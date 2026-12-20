// A projection of owner decisions for the composer. Never acquire context or
// grant permissions here. The operation owner rechecks the live target at use.
type Surface =
  | { kind: "world"; authorized: boolean }
  | { kind: "build" | "play"; workWorld: string | undefined }
  | { kind: "plan"; scopeMatches: boolean; saving: boolean; reviewing: boolean;
      staleQuestion: boolean; action: "question" | "write" | "continue"; editTargetReady: boolean };

const reasons = {
  world: "Verify the current World before sending.",
  work: "Current work is not ready for submission.",
  running: "A request is running.",
  switching: "Waiting for the active conversation.",
  question: "Select the current saved card again before asking.",
  edit: "Choose an available edit target before proposing changes.",
  reply: "Buddy is checking the last reply in this conversation.",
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
  recoveringQuestion?: boolean;
  recovering: boolean;
  history: "loading" | "failed" | "ready";
}) {
  const { surface } = state;
  const plan = surface.kind === "plan" ? surface : null;
  const workReady = surface.kind === "world" ? surface.authorized : surface.kind === "plan" ? surface.scopeMatches : surface.workWorld === state.world;
  const context = !state.verifiedWorld || state.verifiedWorld !== state.world ? "world"
    : !workReady ? "work" : null;
  const busy = state.running;
  const intentBusy = busy || !!context || !!(plan?.saving || plan?.reviewing);
  const occupied = context ?? (busy ? "running" : state.recoveringQuestion ? "reply" : state.recovering ? "recovery"
    : state.switching ? "switching" : intentBusy ? "work" : null);
  const history = state.history === "ready" ? null
    : state.history === "failed" ? "historyError" : "history";
  const blocked = occupied ?? (plan?.action === "continue" ? null : history);
  const questionReady = !occupied && !history && !plan?.staleQuestion;
  const sendBlock = blocked ?? (plan && plan.action !== "continue" && plan.staleQuestion ? "question"
    : plan && plan.action !== "question" && !plan.editTargetReady ? "edit" : null);
  return {
    context, intentBusy, blocked,
    blockedReason: sendBlock && reasons[sendBlock],
    questionReady,
    sendReady: sendBlock === null,
  };
}
