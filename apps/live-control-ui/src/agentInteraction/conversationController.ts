import type {SelectedPassage} from "../api/selectedPassage";
import {WorldReplyTiming} from "./worldReplyTiming";
import {observeDocumentReceipt} from "./documentReceipt";
import {isWorldSelection} from "./authoredGraphReferences";
import type {AgentConversationTurnLifecycleV1, AuthoredReference, WorldConversationSubmission} from "../api/types";

type Retry = Readonly<NonNullable<Baseline["retry_discussion"]>>;
export class RetryUnavailable extends Error {}
type Answer = Readonly<NonNullable<Baseline["question_answer"]>>;
export class QuestionUnavailable extends Error {
  constructor(readonly reason:"stale"|"denied") { super(reason); }
}
type Baseline = WorldConversationSubmission["conversation_baseline"];
export type Thread = Readonly<Pick<Baseline, "expected_active_conversation_id" | "expected_pointer_revision">>;
export type Origin = Readonly<{
  surface: import("../api/types").DiscussionSurface;
  instance: string;
  saved?: import("../api/buildConstructionStream").SavedDiscussionOrigin;
  lineup?: import("../api/buildConstructionStream").SavedLineup;
  pendingScene?: import("../api/buildConstructionStream").PendingScene;
}>;
type Submission =
  | {reader?:DraftReader; references?:readonly AuthoredReference[]; passage?:never; answer?:never; retry?:never}
  | {passage:SelectedPassage; reader?:never; references?:never; answer?:never; retry?:never}
  | {answer:Answer; reader?:never; references?:never; passage?:never; retry?:never}
  | {retry:Retry; reader?:never; references?:never; passage?:never; answer?:never};

export type Message = Readonly<{
  references?: readonly AuthoredReference[];
  key: string;
  text: string;
  passage?: SelectedPassage;
  origin: Origin;
  observedReply: string | null;
  questionAnswer?: Answer;
  retryDiscussion?: Retry;
}>;
// A message accepted before the account has a verified World. Keep only
// local workspace text and its original identity until that check finishes.
export function workspaceIntake(text:string, instance:string) {
  return {key:clientKey(),text,origin:{surface:"workspace",instance}} as const;
}

export type SavedReply = Readonly<{
  world: string;
  conversation: string;
  key: string;
  turn: string;
  sequence: number;
  revision: number;
  status: AgentConversationTurnLifecycleV1;
  origin: Origin;
  text: string;
  answer: string | null;
  user_question?: import("../api/conversationLibraryApi").UserQuestion;
  previous_question?: string;
  graph_write_receipt?: import("../api/types").ConversationGraphWriteReceipt;
  authored_references?: import("../api/types").AuthoredReferenceInput;
  selected_passage?: SelectedPassage;
  build_chat_only?: true;
  accent_preview?: import("../ui/appearanceSettings").AppearanceAccent;
  prepared_roster?: import("../api/conversationLibraryApi").PreparedRoster;
  document_reversal?: import("../api/conversationLibraryApi").DocumentReversal;
  saved_document?: import("../api/types").SavedDocumentLink;
  saved_passage?: import("../api/types").SavedPassageLink;
  saved_loose_end?: import("../api/types").SavedLooseEnd;
  retry_lineage?: import("../api/conversationLibraryApi").ActiveConversationMessages["messages"][number]["retry_lineage"];
  retry_context?: import("../api/conversationRetryApi").TurnRetryContext;
  saved_statblocks?: import("../api/conversationLibraryApi").ActiveConversationMessages["messages"][number]["saved_statblocks"];
  citation_preview?: import("../api/savedCitationPreview").SavedCitationPreview;
  conversation_draft_count?: number;
  build?: import("../api/conversationLibraryApi").BuildSuggestionReference;
  suggestion?: import("../api/conversationLibraryApi").SuggestionReference;
  attachments?: readonly Readonly<Record<string, unknown>>[];
}>;
type RetrievalFrame = import("../api/buildConstructionStream").RetrievalFrame;
type TurnProgress = {kind:"context_ready"} | {kind:"retrieval";frames:readonly RetrievalFrame[]};

export type Row = Readonly<Message & {
  observation: "queued" | "sending" | "checking" | "uncertain" | "held" | "cancelled" | "settled";
  refused?: boolean;
  retryFailure?: true;
  questionFailure?: QuestionUnavailable["reason"];
  saved?: SavedReply;
  preview?: string;
  contextReady?: boolean;
  retrieval?: readonly RetrievalFrame[];
  memoryOnly?: boolean;
  lookupOnly?: boolean;
  unseenLookup?: boolean;
  recovery?: "paused" | "timeout" | "unseen" | "inaccessible";
}>;
// A registration is specific to one mounted revision. It must retire even
// when the user switches away and returns to the same surface instance.
export type DraftReader = Readonly<{
  authoring?: import("./adventureCapture").AdventureReader;
  savedBoundary?: ReturnType<typeof import("./buildCapture").buildReader>;
  build?: ReturnType<typeof import("./buildCapture").buildReader>;
  /** Undefined while saving. Null permanently retires this generation. */
  receipt?: (origin:Origin) => import("../api/buildConstructionStream").SavedSceneReply | null | undefined;
  current: (origin: Origin) => boolean;
  read: () => {title:string; text:string; selection:string; truncated:boolean} | null;
}>;
export function questionState(rows:readonly Row[], turn:string) {
  let pending = false;
  for (const row of rows) {
    if (row.saved?.previous_question === turn) return "retired";
    if (row.questionAnswer?.question_turn !== turn) continue;
    if (row.questionFailure === "stale") return "retired";
    if (row.observation !== "cancelled" && row.observation !== "settled") pending = true;
  }
  return pending ? "pending" : "available";
}
export type Delivery = Readonly<{
  draftReader?: DraftReader;
  account: string;
  world: string;
  message: Message;
  baseline: Readonly<Baseline>;
}>;
export type Submit = (delivery: Delivery, signal: AbortSignal, preview: (text: string) => void,
  observe?: (event: TurnProgress) => void) => Promise<SavedReply>;

// randomUUID is unavailable in some local HTTP workspaces.
export function clientKey(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6]! & 0x0f) | 0x40;
  bytes[8] = (bytes[8]! & 0x3f) | 0x80;
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

export function terminal(status: string) {
  return status === "completed" || status === "failed" || status === "interrupted";
}

/**
 * One owner per authenticated World and intended thread. Surface switches keep
 * the owner. A different thread gets a different owner, even before binding.
 * Only the transport adapter handles raw server data, storage and capabilities.
 */
export function createConversation(
  account: string, world: string, submit: Submit, timeoutMs: number,
) {
  if (!account || !world || !Number.isSafeInteger(timeoutMs) || timeoutMs <= 0)
    throw new Error("Invalid conversation scope or deadline.");
  let thread: Thread | undefined;
  let rows: readonly Row[] = [];
  let disposed = false;
  let active: {key: string; abort: AbortController; timer: ReturnType<typeof setTimeout>} | undefined;
  const listeners = new Set<() => void>();
  // A fresh empty selection can release distinct sends. The original key
  // stays uncertain and can only be inspected, never selected by pump.
  const unassigned = new Set<string>();
  const timings = new Map<string, WorldReplyTiming>();
  const readers = new Map<string, DraftReader>();
  const deadlines = new Map<string, ReturnType<typeof setTimeout>>();
  const publish = (next: readonly Row[]) => {
    rows = next;
    listeners.forEach(listener => listener());
  };
  function replace(row: Row) {
    const index = rows.findIndex(old => old.key === row.key);
    if (index < 0) return;
    const next = rows.slice();
    next[index] = row;
    // Only a newly learned sequence can change order. Leave local rows
    // in place and move saved rows into their durable order.
    if (row.saved && !rows[index]!.saved) {
      const saved = next.filter(item => item.saved).sort((a,b) => a.saved!.sequence - b.saved!.sequence);
      let cursor = 0;
      for (let i = 0; i < next.length; i++) {
        if (next[i]!.saved) next[i] = saved[cursor++]!;
      }
    }
    publish(next);
  }
  function clearDeadline(key: string) {
    clearTimeout(deadlines.get(key));
    deadlines.delete(key);
  }
  function release(key: string) {
    if (active?.key !== key) return;
    const attempt = active;
    active = undefined;
    clearTimeout(attempt.timer);
    attempt.abort.abort();
  }

  // Both exact lookup and the terminal response use this path. A verified
  // late outcome can settle an uncertain row but cannot change another row.
  function reconcile(reply: SavedReply) {
    if (disposed || !thread || reply.world !== world) return false;
    const row = rows.find(item => item.key === reply.key);
    if (!row || !["sending", "checking", "uncertain"].includes(row.observation)
        || (row.lookupOnly ? !reply.text.trim() : reply.text !== row.text) || reply.origin.surface !== row.origin.surface
        || reply.origin.instance !== row.origin.instance
        || !reply.conversation || !reply.turn
        || (thread.expected_active_conversation_id !== null
          && thread.expected_active_conversation_id !== reply.conversation)
        || !Number.isSafeInteger(reply.sequence) || reply.sequence < 1
        || !Number.isSafeInteger(reply.revision) || reply.revision < 1
        || (row.saved && (row.saved.turn !== reply.turn || row.saved.sequence !== reply.sequence
          || row.saved.revision > reply.revision))
        || rows.some(item => item.key !== row.key && item.saved
          && (item.saved.turn === reply.turn || item.saved.sequence === reply.sequence))) return false;
    if (thread.expected_active_conversation_id === null) {
      thread = {expected_active_conversation_id:reply.conversation,
        expected_pointer_revision:thread.expected_pointer_revision + 1};
    }
    readers.delete(row.key);
    const done = terminal(reply.status);
    if (reply.status === "completed") timings.get(row.key)?.mark("completed");
    const observing = active?.key === row.key;
    replace({...row, text:reply.text, lookupOnly:undefined, saved:{...reply, origin:row.origin},
      observation:done ? "settled" : observing ? "checking" : "uncertain",
      recovery:undefined, memoryOnly:done ? undefined : row.memoryOnly,
      preview:done ? undefined : row.preview});
    if (done) release(row.key);
    const undo=reply.document_reversal;
    if (undo && reply.status==="completed") {
      observeDocumentReceipt({world,turn:undo.original,documentId:undo.document_id,undone:true});
    }
    if (!active) queueMicrotask(pump);
    return true;
  }

  function uncertain(key: string) {
    if (disposed || active?.key !== key) return;
    const row = rows.find(item => item.key === key)!;
    replace({...row, observation:"uncertain"});
    release(key);
    // A lost first response cannot authorize creating another thread.
    if (thread?.expected_active_conversation_id) queueMicrotask(pump);
  }

  async function pump() {
    if (disposed || active || !thread) return;
    if (thread.expected_active_conversation_id === null && rows.some(row => row.observation === "uncertain" && !unassigned.has(row.key))) return;
    const row = rows.find(item => item.observation === "queued" || item.observation === "held");
    if (!row) return;
    const {key, origin, text, observedReply, references, passage} = row;
    const draftReader = readers.get(key);
    readers.delete(key);
    clearDeadline(key);
    const abort = new AbortController();
    active = {key, abort, timer:setTimeout(() => uncertain(key), timeoutMs)};
    const baseline = {...thread, ...(row.retryDiscussion && {retry_discussion:row.retryDiscussion}), ...(row.questionAnswer && {question_answer:row.questionAnswer}),
      observed_reply_id:thread.expected_active_conversation_id ? observedReply : null};
    replace({...row, observation:"sending"});
    if (disposed || active?.key !== key) return;
    try {
      timings.get(key)?.mark("submit");
      const reply = await submit({account, world, ...(draftReader && {draftReader}), message:{key, origin, text, observedReply, ...(references && {references}), ...(passage && {passage})}, baseline},
        abort.signal, preview => {
          if (disposed || active?.key !== key) return;
          const current = rows.find(item => item.key === key)!;
          const timing = timings.get(key);
          if (timing && timing.elapsed.preview === undefined && preview.trim()) timing.mark("preview");
          replace({...current, preview});
        }, event => {
          if (disposed || active?.key !== key) return;
          const current = rows.find(item => item.key === key)!;
          if (event.kind === "context_ready") replace({...current, contextReady:true});
          else replace({...current, retrieval:[...current.retrieval ?? [],...event.frames]});
        });
      if (reply.key !== key || !reconcile(reply)) uncertain(key);
    } catch (error) {
      if (error instanceof RetryUnavailable && row.retryDiscussion && active?.key === key && !disposed) {
        release(key);
        replace({...row, observation:"settled", retryFailure:true});
        queueMicrotask(pump);
      } else if (error instanceof QuestionUnavailable && row.questionAnswer && active?.key === key && !disposed) {
        release(key);
        replace({...row, observation:"settled", questionFailure:error.reason});
        queueMicrotask(pump);
      } else uncertain(key);
    }
  }

  function enqueue(text:string, origin:Origin, observedReply:string|null, submission:Submission, originalKey?:string) {
    const {reader,answer,retry,references,passage} = submission;
    if (disposed || !text.trim()) return null;
    if (retry && (reader || answer || references || origin.saved || origin.pendingScene || !thread?.expected_active_conversation_id
      || rows.some(row => row.retryDiscussion?.turn_id === retry.turn_id && row.observation !== "cancelled"))) return null;
    if (answer && (!observedReply || !thread?.expected_active_conversation_id
      || questionState(rows,answer.question_turn) !== "available")) return null;
    const key = originalKey ?? clientKey();
    // Each selection is a flat, closed record. Copy it before notifying
    // subscribers or waiting for the thread, without opening any source.
    const selected = references?.length && isWorldSelection(references, world)
      ? Object.freeze(references.map(ref => Object.freeze({...ref}))) : undefined;
    const row: Row = {key, ...(selected && {references:selected}), ...(passage && {passage:Object.freeze({...passage})}), text, origin:Object.freeze({...origin}), observedReply, observation:"queued",
      ...(retry && {retryDiscussion:Object.freeze({...retry})}),
      ...(answer && {questionAnswer:Object.freeze({...answer})})};
    if (!originalKey) timings.set(key, new WorldReplyTiming());
    if (reader && !answer) readers.set(key,reader);
    deadlines.set(key, setTimeout(() => {
      deadlines.delete(key);
      if (!disposed && rows.find(item => item.key === key)?.observation === "queued")
        replace({...row, observation:"held"});
    }, timeoutMs));
    publish([...rows, row]);
    queueMicrotask(pump);
    return key;
  }

  return {
    snapshot: () => rows,
    timing: (key: string) => timings.get(key),
    pointer: () => thread && {...thread},
    subscribe(listener: () => void) {
      if (!disposed) listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    // Bind only the initial verified pointer. A refresh cannot redirect a
    // submitted message. Replace this owner when the intended thread changes.
    bind(initial: Thread) {
      if (disposed || thread || !Number.isSafeInteger(initial.expected_pointer_revision)
          || initial.expected_pointer_revision < 0 || initial.expected_active_conversation_id === "") return false;
      thread = {expected_active_conversation_id:initial.expected_active_conversation_id,
        expected_pointer_revision:initial.expected_pointer_revision};
      queueMicrotask(pump);
      return true;
    },
    accept(text: string, origin: Origin, observedReply: string | null = null, submission:Submission = {}) {
      return enqueue(text,origin,observedReply,submission);
    },
    adopt({key,text,origin}:ReturnType<typeof workspaceIntake>) {
      // Only the initial, unbound owner can take the local queue. Never
      // import an action, reference, draft reader or observed reply with it.
      if (thread || rows.some(row=>row.key===key)) return null;
      return enqueue(text,{surface:"workspace",instance:origin.instance},null,{},key);
    },
    cancel(key: string) {
      const row = rows.find(item => item.key === key);
      if (!row || (row.observation !== "queued" && row.observation !== "held")) return false;
      clearDeadline(key);
      readers.delete(key);
      replace({...row, observation:"cancelled"});
      return true;
    },
    reconcile,
    // Only a typed admission conflict AND an authorized unseen lookup can
    // settle an unsaved row. A timeout or a missing reply alone cannot.
    confirmRefusal(key:string) {
      const row=rows.find(item=>item.key===key);
      if (disposed || row?.observation!=="uncertain" || row.saved || row.lookupOnly) return;
      replace({...row,observation:"settled",refused:true,recovery:undefined,memoryOnly:undefined});
      queueMicrotask(pump);
    },
    confirmFirstDestination(key:string, revision:number, reservation:string|null) {
      if (disposed || thread?.expected_active_conversation_id !== null
        || thread.expected_pointer_revision !== revision
        || !rows.some(row=>row.key===key && row.observation==="uncertain" && !row.saved)) return false;
      if (reservation===null) unassigned.add(key);
      else {
        // A reservation identifies the destination only. The turn stays
        // uncertain until an exact saved outcome confirms its own status.
        thread={expected_active_conversation_id:reservation,expected_pointer_revision:revision+1};
      }
      queueMicrotask(pump);
      return true;
    },
    // A retained key may reserve a first send, never supply transcript text.
    observe(key:string, origin:Origin, retryDiscussion?:Retry) {
      if (disposed || !thread || rows.some(row => row.key === key)) return false;
      publish([...rows,{key, origin, ...(retryDiscussion && {retryDiscussion}), text:"", observedReply:null, lookupOnly:true, observation:"uncertain"}]);
      return true;
    },
    note(key: string, patch: Pick<Row, "recovery" | "memoryOnly">) {
      const row = rows.find(item => item.key === key);
      if (disposed || !row || row.observation === "settled") return;
      // Scheduling updates don't change the last actual lookup result.
      const result = patch.recovery;
      if (row.lookupOnly && (result === "unseen" || result === "inaccessible" || result === "timeout")) {
        replace({...row,...patch,unseenLookup:result === "unseen"});
      } else replace({...row,...patch});
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      if (active) release(active.key);
      deadlines.forEach(timer => clearTimeout(timer));
      deadlines.clear();
      readers.clear();
      timings.clear();
      publish([]);
      listeners.clear();
    },
  };
}
