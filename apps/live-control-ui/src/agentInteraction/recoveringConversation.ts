import {readActiveSelection} from "../api/conversationLibraryApi";
import {createConversation, type Thread, type Submit, type SavedReply} from "./conversationController";
import {ConversationChanged, discussionTransport, readDiscussion, type DiscussionLookup, type ScopeCheck} from "./conversationDelivery";
import {discussionPrefix, saveConversationRequest, removeConversationRequest} from "./conversationRequestStorage";
import {discussionSurfaces} from "../api/types";
import {observeRecovery} from "./recoverySchedule";

type Pending = {
  lookup: DiscussionLookup;
  bytes?: string;
  verifyFirst?: boolean;
  refused?: boolean;
  unassigned?: boolean;
  candidate?: string;
  stop?: () => void;
  wake?: () => void;
  paused?: boolean;
  read?: AbortController;
};

const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

// Persist only lookup coordinates. Reload gets text from the authorized server.
// No retained record is a submission or permission to change the active pointer.
export function createRecoveringConversation(account:string, world:string, current:ScopeCheck,
  timeoutMs:number, submit:Submit = discussionTransport(current), onCompleted?:(reply:SavedReply)=>void) {
  const prefix = discussionPrefix(account,world);
  const pending = new Map<string,Pending>();
  let disposed = false;
  const live = () => !disposed && current(account,world);

  const owner = createConversation(account,world,(delivery,signal,preview,observe) => {
    if (!live()) throw new Error("Retired conversation.");
    const {key,origin} = delivery.message;
    const record: Pending = {lookup:{account,world,message:delivery.message,baseline:delivery.baseline}};
    pending.set(key,record);
    try {
      const bytes = JSON.stringify({origin:{surface:origin.surface,instance:origin.instance},conversation:delivery.baseline.expected_active_conversation_id,
        revision:delivery.baseline.expected_pointer_revision,
        ...(delivery.baseline.retry_discussion && {retry:delivery.baseline.retry_discussion})});
      saveConversationRequest(localStorage,prefix+key,bytes);
      record.bytes = bytes;
    } catch {
      owner.note(key,{memoryOnly:true});
    }
    signal.throwIfAborted();
    return submit(delivery,signal,preview,observe).catch(error=>{
      if (!signal.aborted && error instanceof ConversationChanged) record.refused=true;
      throw error;
    });
  },timeoutMs);

  function finish(key:string, record:Pending) {
    pending.delete(key);
    record.stop?.();
    record.read?.abort();
    if (record.bytes) {
      try { removeConversationRequest(localStorage,prefix+key,record.bytes); }
      catch { /* A later mount can verify this identity again. */ }
    }
  }

  async function inspect(key:string, record:Pending) {
    if (!live() || record.read || pending.get(key) !== record) return;
    const abort = new AbortController();
    record.read = abort;
    const timer = setTimeout(() => abort.abort(),timeoutMs);
    try {
      let destination:string|null|undefined;
      const reply = await Promise.race([
        (async () => {
          const found = await readDiscussion(record.lookup,current,abort.signal);
          if (!found && !record.refused && record.lookup.baseline.expected_active_conversation_id===null
              && owner.pointer()?.expected_active_conversation_id===null
              && (!record.unassigned || owner.snapshot().some(row=>
                row.observation==="queued" || row.observation==="held"
                || (row.observation==="uncertain" && !pending.get(row.key)?.unassigned)))) {
            // An unseen outcome says nothing about reservations. Check the
            // exact empty destination too. Admission still compares its revision
            // under lock if a delayed first send or another tab wins the race.
            const revision=record.lookup.baseline.expected_pointer_revision;
            const selection=await readActiveSelection(world,abort.signal,key);
            if (selection.active_conversation_id===null && selection.pointer_revision===revision) destination=null;
            else if (selection.reserved_by===key && selection.pointer_revision===revision+1)
              destination=selection.active_conversation_id;
          }
          if (found && record.verifyFirst) {
            // Local storage cannot assign a thread. Check the new pointer before
            // letting queued follow-ups inherit a recovered first response.
            const page = await readActiveSelection(world,abort.signal);
            if (page.active_conversation_id !== found.conversation || page.next_turn_sequence <= found.sequence
                || page.pointer_revision !== record.lookup.baseline.expected_pointer_revision + 1)
              throw new Error("First assignment could not be verified.");
          }
          return found;
        })(),
        new Promise<never>((_,reject) => abort.signal.addEventListener("abort",() => reject(abort.signal.reason),{once:true})),
      ]);
      if (!live() || pending.get(key) !== record || abort.signal.aborted) return;
      if (!reply) {
        if (record.refused) {
          owner.confirmRefusal(key);
          return;
        }
        if (destination!==undefined && (!record.unassigned || destination!==null)) {
          const confirmed=owner.confirmFirstDestination(key,record.lookup.baseline.expected_pointer_revision,destination);
          record.unassigned=confirmed && destination===null;
        }
        owner.note(key,{recovery:"unseen"});
        return;
      }
      if (record.candidate) {
        if (reply.conversation !== record.candidate) {
          pending.delete(key);
          record.stop?.();
          return;
        }
        record.candidate = undefined;
        owner.observe(key,record.lookup.message.origin);
      }
      if (owner.reconcile(reply)) {
        record.verifyFirst = false;
        return reply.revision;
      }
    } catch {
      if (live() && pending.get(key) === record)
        owner.note(key,{recovery:abort.signal.aborted ? "timeout" : "inaccessible"});
    } finally {
      clearTimeout(timer);
      record.read = undefined;
    }
  }

  function watch(key:string, record:Pending) {
    if (record.stop) return;
    // observeRecovery may announce offline synchronously.
    record.stop = () => {};
    const schedule = observeRecovery(() => inspect(key,record),
      paused => {
        // A manual check changes the visible result without restarting the clock.
        record.paused=paused;
        owner.note(key,{recovery:paused ? "paused" : undefined});
      }, {preferRecentPending:true});
    record.stop=schedule;
    record.wake=schedule.resume;
    if (record.refused) void inspect(key,record);
  }

  owner.subscribe(() => {
    if (!pending.size || disposed) return;
    for (const row of owner.snapshot()) {
      const record = pending.get(row.key);
      if (!record) continue;
      if (row.observation === "settled") {
        finish(row.key,record);
        // Notify once after reconciliation, including exact lookup on a retired thread.
        if (row.saved?.status === "completed" && live() && onCompleted) {
          try { onCompleted(row.saved); }
          catch { console.warn("Conversation result refresh failed."); }
        }
      } else if (row.observation === "uncertain" || row.observation === "checking") watch(row.key,record);
    }
  });

  function resume(thread:Thread) {
    const conversation = thread.expected_active_conversation_id;
    if (!live()) return;
    let keys:string[];
    try { keys = Object.keys(localStorage).filter(k => k.startsWith(prefix)); }
    catch { return; }
    for (const storageKey of keys) {
      const key = storageKey.slice(prefix.length);
      if (!uuid.test(key) || pending.has(key)) continue;
      try {
        const bytes = localStorage.getItem(storageKey);
        if (!bytes) continue;
        const data = JSON.parse(bytes);
        const {origin,revision,retry} = data;
        if ("retry" in data && (!conversation || data.conversation!==conversation
          || typeof retry?.turn_id!=="string" || !uuid.test(retry.turn_id)
          || !Number.isSafeInteger(retry.revision) || retry.revision<1)) continue;
        const retryDiscussion=retry && {turn_id:retry.turn_id,revision:retry.revision};
        if (!Number.isSafeInteger(revision) || revision < 0 || revision > thread.expected_pointer_revision
            || (conversation === null
              ? data.conversation !== null || revision !== thread.expected_pointer_revision
              : data.conversation !== conversation && !(data.conversation === null && revision < thread.expected_pointer_revision))
            || !discussionSurfaces.includes(origin.surface)
            || typeof origin.instance !== "string" || !origin.instance.trim()) continue;
        // A lost first acknowledgement may belong to another thread. Probe
        // off transcript until the server identifies its conversation.
        const candidate = data.conversation === null && conversation ? conversation : undefined;
        const record:Pending = {bytes, candidate, verifyFirst:conversation === null,
          lookup:{account,world,message:{key,origin},baseline:{...thread,
            ...(retryDiscussion && {retry_discussion:retryDiscussion}),
            expected_active_conversation_id:data.conversation,observed_reply_id:null}}};
        pending.set(key,record);
        if (candidate) watch(key,record);
        else if (!owner.observe(key,origin,retryDiscussion)) pending.delete(key);
      } catch { /* Keep unreadable entries intact and continue scanning. */ }
    }
  }

  return {
    ...owner,
    accept(...args:Parameters<typeof owner.accept>) {
      const key=owner.accept(...args);
      // A new send can need the first assignment after background checks
      // stopped. Resume exact reads without waiting for focus or manual retry.
      if (key && owner.pointer()?.expected_active_conversation_id===null && live()) {
        for (const row of owner.snapshot()) {
          const record=pending.get(row.key);
          if (row.observation==="uncertain" && record?.paused) record.wake?.();
        }
      }
      return key;
    },
    bind(thread:Thread) {
      if (!owner.bind(thread)) return false;
      resume(thread);
      return true;
    },
    check(key:string) {
      const record = pending.get(key);
      if (record) return inspect(key,record);
    },
    dispose() {
      disposed = true;
      for (const record of pending.values()) {
        record.stop?.();
        record.read?.abort();
      }
      pending.clear();
      owner.dispose();
    },
  };
}
