import {getWorldAgentNewConversationStatus,postWorldAgentNewConversation} from "../api/liveApi";
import type {WorldAgentNewConversationRequestV1} from "../api/types";
import {resumeConversation,type ResumeConversationCommand} from "../api/conversationLibraryApi";
import {clientKey,type Thread} from "./conversationController";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasExactKeys(value: unknown, keys: readonly string[]): value is Record<string, unknown> {
  if (!isRecord(value)) return false;
  const actual = Object.keys(value);
  return actual.length === keys.length && keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
}

export function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  if (isRecord(value)) {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`).join(",")}}`;
  }
  const encoded = JSON.stringify(value);
  if (encoded === undefined) throw new Error("Unsupported value in canonical JSON payload.");
  return encoded;
}

export async function commandCanonicalDigest(value: unknown): Promise<string> {
  const bytes = canonicalJson(value).replace(/[\u007f-\uffff]/g,
    (character) => `\\u${character.charCodeAt(0).toString(16).padStart(4, "0")}`);
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(bytes));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function newConversationRequestFingerprint(worldId: string, request: WorldAgentNewConversationRequestV1): Promise<string> {
  return commandCanonicalDigest({ world_id: worldId, expected_pointer_revision: request.expected_pointer_revision,
    expected_active_conversation_id: request.expected_active_conversation_id });
}

export async function confirmedNewConversationStatus(value: unknown, worldId: string,
  request: WorldAgentNewConversationRequestV1): Promise<boolean> {
  if (!hasExactKeys(value, ["schema", "world_id", "command_id", "command_kind", "expected_pointer_revision",
    "expected_active_conversation_id", "request_fingerprint", "status", "receipt"])
    || value.schema !== "dmb_agent_new_conversation_status_v1" || value.world_id !== worldId
    || value.command_id !== request.command_id || value.command_kind !== "new"
    || value.expected_pointer_revision !== request.expected_pointer_revision
    || value.expected_active_conversation_id !== request.expected_active_conversation_id
    || value.request_fingerprint !== await newConversationRequestFingerprint(worldId, request)
    || value.status !== "confirmed") return false;
  const receipt = value.receipt;
  return hasExactKeys(receipt, ["schema", "conversation_id", "active_conversation_id", "pointer_revision", "recorded_at"])
    && receipt.schema === "dmb_agent_new_conversation_receipt_v1"
    && typeof receipt.conversation_id === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(receipt.conversation_id)
    && receipt.conversation_id !== request.expected_active_conversation_id
    && receipt.active_conversation_id === receipt.conversation_id
    && Number.isSafeInteger(receipt.pointer_revision) && typeof receipt.pointer_revision === "number"
    && receipt.pointer_revision > request.expected_pointer_revision
    && typeof receipt.recorded_at === "string" && Number.isFinite(Date.parse(receipt.recorded_at));
}

export type Selection = {key:string; verify:(signal:AbortSignal)=>Promise<Thread>};

// Run only from explicit user activation. React remounts, timeouts and status
// checks may observe the same operation, but must never dispatch it again.
export function selectThread(world:string, from:Thread, reopen?:ResumeConversationCommand):Selection {
  const revision = from.expected_pointer_revision + 1;
  const target = (id:string):Thread => ({expected_active_conversation_id:id,expected_pointer_revision:revision});
  let timedOut = false;
  // After a missing response, subsequent attempts inspect server state only.
  // StrictMode cleanup aborts the first observer before it gets a microtask.
  const wait = async <T,>(promise:Promise<T>,signal:AbortSignal) => {
    await Promise.resolve();
    if (signal.aborted) throw signal.reason;
    if (timedOut) return;
    const expired = () => { timedOut = true; };
    signal.addEventListener("abort",expired,{once:true});
    try {
      const result = await promise;
      if (signal.aborted) throw signal.reason;
      return result;
    } finally {signal.removeEventListener("abort",expired);}
  };
  if (reopen) {
    if (reopen.world_id !== world || reopen.expected_pointer_revision !== from.expected_pointer_revision
        || reopen.expected_active_conversation_id !== from.expected_active_conversation_id
        || reopen.conversation_id === from.expected_active_conversation_id)
      throw new Error("Conversation selection changed.");
    // The requested identity is known even if the acknowledgment is lost.
    // The host must independently match both the active ID and next revision.
    const result = resumeConversation(reopen).then(() => undefined, () => undefined);
    return {key:reopen.command_id,verify:async signal => {
      await wait(result,signal);
      return target(reopen.conversation_id);
    }};
  }
  const request:WorldAgentNewConversationRequestV1 = {
    schema:"dmb_agent_new_conversation_v1",command_id:clientKey(),...from,
  };
  const response = postWorldAgentNewConversation(world,request).then(value => {
    if (value?.schema === "dmb_agent_new_conversation_response_v1" && value.world_id === world
        && value.conversation_id && value.conversation_id !== from.expected_active_conversation_id
        && value.active_conversation_id === value.conversation_id && value.pointer_revision === revision)
      return target(value.conversation_id);
  }).catch(() => undefined);
  return {key:request.command_id,verify:async signal => {
    const receipt = await wait(response,signal);
    if (receipt) return receipt;
    const status = await getWorldAgentNewConversationStatus(world,request);
    if (await confirmedNewConversationStatus(status,world,request) && status.receipt?.pointer_revision === revision)
      return target(status.receipt.conversation_id);
    throw new Error("New conversation is unconfirmed.");
  }};
}
