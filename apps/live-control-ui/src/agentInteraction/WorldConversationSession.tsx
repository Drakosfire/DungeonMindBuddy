import {lazy,Suspense,useLayoutEffect,useRef, useMemo, useState, useSyncExternalStore} from "react";
import {readActiveConversationMessages, type ActiveConversationMessages} from "../api/conversationLibraryApi";
import {ConversationComposer, ConversationDeliveryStatus} from "./ConversationComposer";
import {useConversationComposerDrafts} from "./conversationComposerDrafts";
import {clientKey,terminal} from "./conversationController";
import type {DraftReader, Origin, Row} from "./conversationController";
import {createRecoveringConversation} from "./recoveringConversation";
import {selectThread,type Selection} from "./conversationSelection";
import type {ResumeConversationCommand} from "../api/conversationLibraryApi";
import {observeRecovery} from "./recoverySchedule";

const Library = lazy(async () => ({default:(await import("./ConversationLibrary")).ConversationLibrary}));

export type WorkspaceBinding = Readonly<{
  account:string;
  world:string;
  origin: Origin;
  draftKey: string;
  draftReader?: DraftReader;
}>;

/** A workspace with no domain bindings needs only an opaque instance. */
export function registerWorkspace(account:string, world:string, instance:string):WorkspaceBinding {
  // Match the wire identity exactly. A malformed registration still gets
  // conversation, with a fresh key isolated from every existing draft.
  const trimmed = instance.trim();
  const key = /^[a-zA-Z0-9._:-]{1,128}$/.test(trimmed) ? trimmed : clientKey();
  return {account,world,origin:{surface:"workspace",instance:key},draftKey:"workspace:" + key};
}

type RowStatus = ActiveConversationMessages["messages"][number]["status"];
type Session = ReturnType<typeof createRecoveringConversation>;
type Props = {account:string; world:string; workspace:WorkspaceBinding};

// The parent keys this lifetime by principal and World, never by the active editor.
export function WorldConversationSession(props:Props) {
  const {account,world} = props;
  const [active,setActive] = useState<{owner:Session;selection?:Selection}>();
  const sessions = useRef(new Set<Session>()).current;
  function start(selection?:Selection) {
    const owner:Session = createRecoveringConversation(account,world,
      (a,w) => sessions.has(owner) && account === a && world === w, 60_000);
    sessions.add(owner);
    setActive({owner,selection});
  }
  useLayoutEffect(() => {
    start();
    return () => {
      for (const session of sessions) session.dispose();
      sessions.clear();
    };
  },[account,world]);

  function select(next?:Selection) {
    if (!active) return;
    const previous = active.owner;
    // A switch retires the view. Finish observing dispatched requests against
    // their captured thread until they settle or exhaust the recovery budget.
    const release = () => {
      if (previous.snapshot().some(row => row.observation !== "settled"
          && row.observation !== "cancelled" && row.recovery !== "paused")) return;
      unsubscribe();
      sessions.delete(previous);
      previous.dispose();
    };
    const unsubscribe = previous.subscribe(release);
    release();
    start(next);
  }
  return active ? <Conversation key={active.selection?.key ?? "initial"} {...props} {...active} select={select}/> : null;
}

type SelectedProps = Props & {selection?:Selection;select:(next?:Selection)=>void};

function Conversation({account,world,workspace,owner,selection,select}:SelectedProps & {owner:Session}) {
  const rows = useSyncExternalStore(owner.subscribe,owner.snapshot);
  const [page,setPage] = useState<ActiveConversationMessages>();
  const [library,setLibrary] = useState(false);
  const [unconfirmed,setUnconfirmed] = useState(false);
  const [paused,setPaused] = useState(false);
  const [attempt,retry] = useState(0);
  const {origin,draftKey,draftReader} = workspace;
  const drafts = useConversationComposerDrafts(JSON.stringify([account,world]));

  useLayoutEffect(() => {
    let live = true;
    let bound = page;
    let pending:AbortController | undefined;
    let stop:(()=>void) | undefined;
    async function read():Promise<undefined> {
      if (!live || pending) return;
      const abort = new AbortController();
      pending = abort;
      const timer = setTimeout(() => abort.abort(), 10_000);
      try {
        const history = await Promise.race([
          (async () => {
            const intended = !bound && selection ? await selection.verify(abort.signal) : undefined;
            if (abort.signal.aborted) throw abort.signal.reason;
            const history = await readActiveConversationMessages(world,undefined,abort.signal);
            if (intended && (intended.expected_pointer_revision !== history.pointer_revision
                || intended.expected_active_conversation_id !== history.active_conversation_id))
              throw new Error("Selected conversation is no longer active");
            return history;
          })(),
          new Promise<never>((_,reject) => abort.signal.addEventListener("abort",() => reject(abort.signal.reason),{once:true})),
        ]);
        if (!live || abort.signal.aborted) return;
        if (!bound) {
          if (!owner.bind({expected_active_conversation_id:history.active_conversation_id,
                           expected_pointer_revision:history.pointer_revision})) return;
          bound = history;
          setUnconfirmed(false);
        } else {
          if (history.pointer_revision !== bound.pointer_revision || history.conversation_id !== bound.conversation_id)
            throw new Error("Conversation changed during recovery");
          // Observe only the original unfinished turns. Do not import a peer's
          // newer messages or duplicate our own in-flight sends during polling.
          const updates = new Map(history.messages.map(item => [item.turn_id,item]));
          bound = {...bound,messages:bound.messages.map(item => {
            const next = updates.get(item.turn_id);
            return !terminal(item.status) && next && item.idempotency_key === next.idempotency_key
              && item.sequence === next.sequence && item.user_text === next.user_text
              && next.revision >= item.revision ? next : item;
          })};
        }
        setPage(bound);
        setPaused(false);
        if (bound.messages.some(item => !terminal(item.status))) {
          stop ??= observeRecovery(read,setPaused);
        } else {
          live = false;
          stop?.();
        }
      } catch {
        if (live && selection && !bound) setUnconfirmed(true);
        if (live) stop ??= observeRecovery(read,setPaused);
      } finally {
        clearTimeout(timer);
        pending = undefined;
      }
    }
    void read();
    return () => { live = false; stop?.(); pending?.abort(); };
  },[world,owner,attempt,selection]);

  const transcript = useMemo(() => {
    const saved = new Map<string, {
      sequence:number; text:string; answer:string|null; status:RowStatus; row?:Row;
    }>();
    for (const turn of page?.messages ?? []) {
      saved.set(turn.turn_id,{sequence:turn.sequence,text:turn.user_text,
        answer:turn.assistant_text,status:turn.status});
    }
    for (const row of rows) {
      if (!row.saved) continue;
      const prior = saved.get(row.saved.turn);
      if (prior && (terminal(prior.status) || prior.sequence !== row.saved.sequence || prior.text !== row.text)) continue;
      saved.set(row.saved.turn,{sequence:row.saved.sequence,text:row.text,
        answer:row.saved.answer,status:row.saved.status,row});
    }
    return [...saved].sort(([,a],[,b]) => a.sequence - b.sequence);
  },[page,rows]);
  const observedReply = transcript.reduce<string|null>((last,[id,item]) => item.status === "completed" ? id : last,null);
  const pointer = owner.pointer();
  const pending = () => owner.snapshot().some(row =>
    row.observation === "queued" || row.observation === "held");
  const switching = !!selection && !page;
  function choose(command?:ResumeConversationCommand) {
    if (!pointer || pending()) return;
    select(selectThread(world,pointer,command));
  }
  return <section aria-label="World conversation">
    <nav aria-label="Conversation controls">
      <button type="button" disabled={!pointer || pending()} onClick={() => choose()}>New conversation</button>
      <button type="button" onClick={() => setLibrary(true)}>Saved conversations</button>
    </nav>
    {library && <Suspense fallback={<span role="status">Loading conversations…</span>}>
      <Library worldId={world} onClose={() => setLibrary(false)}
        pointer={pointer && {revision:pointer.expected_pointer_revision,activeId:pointer.expected_active_conversation_id}}
        continueDisabledReason={!pointer || pending() ? "Checking the current conversation." : null}
        onContinue={async command => choose(command)}/>
    </Suspense>}
    {switching && <span role="status">{unconfirmed
      ? "Buddy couldn’t confirm the switch. Messages here haven’t been sent."
      : "Opening conversation…"}</span>}
    {switching && unconfirmed && !pending() && <button type="button" onClick={() => select()}>Show active conversation</button>}
    <ol aria-label="Conversation messages" aria-live="polite">
      {transcript.map(([id,item]) => <li key={item.row?.key ?? id}>
        <p>{item.text}</p>
        <p>{item.answer ?? item.row?.preview}</p>
        {item.row ? <ConversationDeliveryStatus row={item.row} owner={owner}/>
          : item.status !== "completed" && <span role="status">{
            item.status === "failed" ? "Buddy couldn’t finish this reply."
            : item.status === "interrupted" ? "Buddy’s reply was interrupted."
            : paused ? "Message saved. Reply checks paused." : "Checking for a saved reply…"
          }</span>}
      </li>)}
      {rows.map(row => row.saved ? null : <li key={row.key}>
        <p>{row.text}</p>
        <p>{row.preview}</p>
        <ConversationDeliveryStatus row={row} owner={owner}/>
      </li>)}
    </ol>
    {paused && <button type="button" onClick={() => retry(n => n+1)}>Check conversation</button>}
    {drafts.composerDraftWarning && <p role="status">{drafts.composerDraftWarning}</p>}
    <ConversationComposer owner={owner} origin={origin} draftReader={draftReader}
      observedReply={observedReply} text={drafts.composerDrafts[draftKey] ?? ""}
      setText={value => drafts.setComposerDrafts(previous => ({...previous,[draftKey]:value}))}/>
  </section>;
}
