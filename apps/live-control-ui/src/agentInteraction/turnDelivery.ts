import type { StreamedWorldTurn } from "../api/buildConstructionStream";
import { continueWorldTurn } from "../api/worldTurnApi";
import { getWorldTurnOutcome } from "../api/liveApi";

type Identity = {conversation_id:string; turn_id:string; revision:number};
type Observed = Identity & {status:string; graph_write:boolean; continuation?:boolean};
const uuid = (value: unknown): value is string => typeof value === 'string'
  && /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(value);

async function observe(request: StreamedWorldTurn, conversation: string|null, signal?: AbortSignal) {
  const world = request.owner_scope.world_id;
  const state = await getWorldTurnOutcome(world, request.turn_id, conversation, {statusOnly:true,signal});
  if (!state || typeof state !== 'object') throw new Error('Invalid delivery state.');
  const row = state as Record<string,unknown>;
  if (row.status === 'unseen') return null;
  if (row.world_id !== world || row.client_turn_id !== request.turn_id
      || !uuid(row.conversation_id) || (conversation !== null && row.conversation_id !== conversation)
      || !uuid(row.turn_id) || row.surface_id !== request.surface.surface_id
      || row.surface_instance_id !== request.surface.instance_id || typeof row.status !== 'string'
      || typeof row.graph_write !== 'boolean' || !Number.isSafeInteger(row.revision) || Number(row.revision) < 1)
    throw new Error('The observed operation does not match the saved request.');
  return row as Observed;
}

// A page refresh can supersede the observer during the POST. Share only
// the wait, never its reply or permission. Each observer verifies its own read.
const inFlight = new Map<string, Promise<void>>();
function waitForContinuation(request: StreamedWorldTurn, identity: Identity) {
  const key = JSON.stringify([request.owner_scope.world_id,request.turn_id,identity]);
  const pending = inFlight.get(key);
  if (pending) return pending;
  const controller = new AbortController();
  let timer: number;
  const timeout = new Promise<never>((_, reject) => {
    timer = window.setTimeout(() => {
      controller.abort();
      reject(new Error('Continuation observation timed out.'));
    }, 7500);
  });
  const wait = Promise.race([continueWorldTurn(request,identity,controller.signal),timeout])
    .then(() => undefined).finally(() => {
      window.clearTimeout(timer);
      inFlight.delete(key);
    });
  inFlight.set(key, wait);
  return wait;
}

/** Only the server can offer continuation. Never settle from the POST response.
 * The original owner checks the intent and revision again before any work. */
export async function observeTurnDelivery(request: StreamedWorldTurn, conversation: string|null,
  retained: () => boolean, signal?: AbortSignal, expected?: Identity) {
  const state = await observe(request, conversation, signal);
  if (!state || state.continuation !== true
      || !(state.graph_write ? state.status === 'effect_uncertain'
        : state.status === 'expired' || state.status === 'abandoned')) return state;
  const {conversation_id, turn_id, revision} = state;
  signal?.throwIfAborted();
  if (expected && (expected.turn_id !== turn_id || expected.conversation_id !== conversation_id
      || expected.revision !== revision)) return state;
  if (!retained()) throw new Error('The saved request changed during recovery.');
  let uncertain = false;
  try {
    await waitForContinuation(request, {conversation_id, turn_id, revision});
  } catch (error) {
    // A 409 from the claim owner may mean another worker already won.
    // A transport failure can leave the same checkpoint available.
    uncertain = !(error instanceof Error && 'status' in error && error.status === 409);
  }
  signal?.throwIfAborted();
  const current = await observe(request, conversation_id, signal);
  if (!current || current.turn_id !== turn_id || current.revision < revision || current.graph_write !== state.graph_write)
    throw new Error('The original turn changed during recovery.');
  if (uncertain && current.revision === revision && current.continuation === true)
    throw new Error('Continuation is still available. Keep the original request.');
  return current;
}

export type SavedRequest = {
  request: Exclude<StreamedWorldTurn,import('../api/types').WorldQuestionRequest>;
  conversationId?: string|null;
  storageKey: string;
  serialized: string;
};

/** Both ascending and descending saved pages are valid. */
export function newestMessage<T extends {sequence:number}>(rows: readonly T[]): T | undefined {
  return rows.reduce<T | undefined>((latest, row) =>
    !latest || row.sequence > latest.sequence ? row : latest, undefined);
}

type MessagePage = import('../api/conversationLibraryApi').ActiveConversationMessages;

/** Only a new commit in the already open conversation can refresh an editor. */
export function newlySavedDocuments(previous: MessagePage | undefined, page: MessagePage) {
  const documents = new Set<string>();
  if (!previous || previous.world_id !== page.world_id || !page.conversation_id
    || page.conversation_id !== page.active_conversation_id || previous.conversation_id !== page.conversation_id) return documents;
  const prior = new Map(previous.messages.map(row => [row.turn_id, row]));
  const lastSequence = newestMessage(previous.messages)?.sequence ?? 0;
  for (const row of page.messages) {
    const link = row.saved_document ?? row.saved_passage;
    if (!link || row.status !== "completed" || link.turn_id !== row.turn_id) continue;
    const old = prior.get(row.turn_id);
    if (old ? old.status === "completed" || old.sequence !== row.sequence : row.sequence <= lastSequence) continue;
    documents.add(link.document_id);
  }
  return documents;
}

/** A page identifies a candidate, never authorizes execution. Ignore archived,
 * unrelated and older work. Receipt validation stays with its surface. */
export async function recoverSavedDelivery(page: import('../api/conversationLibraryApi').ActiveConversationMessages,
  stored: readonly SavedRequest[], correlate:(world:string,turn:string)=>Promise<string|null>, signal:AbortSignal) {
  const row = newestMessage(page.messages);
  if (!row || row.status !== 'unconfirmed' || !page.conversation_id
      || page.active_conversation_id !== page.conversation_id || page.conversation_state !== 'active') return;
  const basis = row.provenance.primary_work;
  for (const item of stored) {
    const req = item.request;
    if ((item.conversationId && item.conversationId !== page.conversation_id)
        || req.owner_scope.world_id !== page.world_id || req.message !== row.user_text
        || req.surface.surface_id !== row.provenance.surface_id
        || req.surface.instance_id !== row.provenance.surface_instance_id
        || (!row.provenance.direct_graph_write && (req.primary_work.kind !== basis.kind
          || req.primary_work.object_id !== basis.object_id || String(req.primary_work.expected_revision) !== basis.revision))
        || await correlate(page.world_id, req.turn_id) !== row.idempotency_key) continue;
    const retained = () => localStorage.getItem(item.storageKey) === item.serialized;
    signal.throwIfAborted();
    if (!retained()) continue;
    const state = await observeTurnDelivery(req, page.conversation_id, retained, signal, {
      conversation_id:page.conversation_id,turn_id:row.turn_id,revision:row.revision,
    });
    signal.throwIfAborted();
    if (!state || state.turn_id !== row.turn_id || !retained()) return;
    return {requestId:req.turn_id, status:state.status, revision:state.revision,
      sameRevision:state.revision === row.revision};
  }
}
