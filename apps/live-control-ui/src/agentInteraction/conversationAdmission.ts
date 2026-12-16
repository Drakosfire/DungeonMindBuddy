import type { WorldAgentConversationHistoryResponse, WorldAgentConversationHistoryTurn, WorldConversationSubmission } from "../api/types";

type History = Pick<WorldAgentConversationHistoryResponse,
  "world_id" | "conversation_id" | "active_conversation_id" | "pointer_revision">;

/** Capture once at Send. A later draft capture cannot select a different conversation. */
export function conversationSubmission(pointer: History, visible: WorldAgentConversationHistoryResponse | null,
  answer?: WorldConversationSubmission["conversation_baseline"]["question_answer"]): WorldConversationSubmission {
  if (pointer.active_conversation_id !== pointer.conversation_id || !visible
    || visible.world_id !== pointer.world_id || visible.conversation_id !== pointer.conversation_id
    || visible.active_conversation_id !== pointer.active_conversation_id
    || visible.pointer_revision !== pointer.pointer_revision) {
    throw new Error("The conversation changed. Refresh the conversation before sending.");
  }
  const latest = visible.turns.reduce<WorldAgentConversationHistoryTurn | undefined>(
    (prior, turn) => turn.lifecycle_status === "completed" && (!prior || prior.sequence < turn.sequence) ? turn : prior, undefined);
  return {conversation_baseline: {
    expected_active_conversation_id: pointer.active_conversation_id,
    expected_pointer_revision: pointer.pointer_revision,
    observed_reply_id: latest?.turn_id ?? null,
    ...(answer && {question_answer:answer}),
  }};
}

export function isConversationBaseline(value: unknown): value is WorldConversationSubmission["conversation_baseline"] {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const row = value as Record<string, unknown>;
  const id = (v: unknown) => typeof v === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
  if ("question_answer" in row) {
    const answer = row.question_answer as Record<string, unknown>
    if (!answer || !id(row.observed_reply_id) || !id(answer.question_turn)
        || (answer.action === "select" ? !id(answer.key) || Object.keys(answer).length !== 3
          : (answer.action !== "cancel" && answer.action !== "apply" && answer.action !== "text" && answer.action !== "reject" && answer.action !== "search") || Object.keys(answer).length !== 2)) return false
  }
  return Object.keys(row).every(k => ["expected_active_conversation_id", "expected_pointer_revision", "observed_reply_id", "question_answer"].includes(k))
    && (row.expected_active_conversation_id === null || id(row.expected_active_conversation_id))
    && Number.isSafeInteger(row.expected_pointer_revision) && Number(row.expected_pointer_revision) >= 0
    && (row.observed_reply_id === null || (row.expected_active_conversation_id !== null && id(row.observed_reply_id)));
}
