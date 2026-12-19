import {useLayoutEffect, useMemo, useState, useSyncExternalStore} from "react";
import {getWorldAgentConversationHistory} from "../api/liveApi";
import type {WorldAgentConversationHistoryResponse} from "../api/types";
import {ConversationComposer, ConversationDeliveryStatus} from "./ConversationComposer";
import {useConversationComposerDrafts} from "./conversationComposerDrafts";
import {conversationSubmission, isConversationBaseline} from "./conversationAdmission";
import type {DraftReader, Origin, Row} from "./conversationController";
import {createRecoveringConversation} from "./recoveringConversation";
import {observeRecovery} from "./recoverySchedule";

export type WorkspaceBinding = Readonly<{
  account:string;
  world:string;
  origin: Origin;
  draftKey: string;
  draftReader?: DraftReader;
}>;

type Session = ReturnType<typeof createRecoveringConversation>;
type Props = {account:string; world:string; workspace:WorkspaceBinding};

// The parent keys this lifetime by principal and World, never by the active editor.
export function WorldConversationSession(props:Props) {
  const {account, world} = props;
  const [owner,setOwner] = useState<Session>();
  useLayoutEffect(() => {
    let live = true;
    const session = createRecoveringConversation(account,world,
      (a,w) => live && account === a && world === w, 60_000);
    setOwner(session);
    return () => {
      live = false;
      session.dispose();
    };
  },[account,world]);
  return owner ? <Conversation {...props} owner={owner}/> : null;
}

function Conversation({account,world,workspace,owner}:Props & {owner:Session}) {
  const rows = useSyncExternalStore(owner.subscribe,owner.snapshot);
  const [page,setPage] = useState<WorldAgentConversationHistoryResponse>();
  const [paused,setPaused] = useState(false);
  const [attempt,retry] = useState(0);
  const {origin,draftKey,draftReader} = workspace;
  const drafts = useConversationComposerDrafts(JSON.stringify([account,world]));

  useLayoutEffect(() => {
    let live = true;
    let pending:AbortController | undefined;
    let stop:(()=>void) | undefined;
    async function read():Promise<undefined> {
      if (!live || pending) return;
      const abort = new AbortController();
      pending = abort;
      const timer = setTimeout(() => abort.abort(), 10_000);
      try {
        const history = await Promise.race([
          getWorldAgentConversationHistory(world,{limit:50, signal:abort.signal}),
          new Promise<never>((_,reject) => abort.signal.addEventListener("abort",() => reject(abort.signal.reason),{once:true})),
        ]);
        if (!live || abort.signal.aborted) return;
        const baseline = conversationSubmission(history,history).conversation_baseline;
        if (history.world_id !== world || !isConversationBaseline(baseline)
            || (history.conversation_state === "absent") !== (history.conversation_id === null))
          throw new Error("Unverified conversation pointer");
        if (owner.bind(baseline)) {
          live = false;
          stop?.();
          setPage(history);
          setPaused(false);
        }
      } catch {
        if (live) stop ??= observeRecovery(read,setPaused);
      } finally {
        clearTimeout(timer);
        pending = undefined;
      }
    }
    void read();
    return () => { live = false; stop?.(); pending?.abort(); };
  },[world,owner,attempt]);

  const transcript = useMemo(() => {
    const saved = new Map<string, {
      sequence:number; text:string; answer:string|null; complete:boolean; row?:Row;
    }>();
    for (const turn of page?.turns ?? []) {
      saved.set(turn.turn_id,{sequence:turn.sequence,text:turn.user_text,
        answer:turn.assistant_text,complete:turn.lifecycle_status === "completed"});
    }
    for (const row of rows) {
      if (!row.saved) continue;
      const prior = saved.get(row.saved.turn);
      if (prior?.complete || (prior && (prior.sequence !== row.saved.sequence || prior.text !== row.text))) continue;
      saved.set(row.saved.turn,{sequence:row.saved.sequence,text:row.text,
        answer:row.saved.answer,complete:row.saved.status === "completed",row});
    }
    return [...saved].sort(([,a],[,b]) => a.sequence - b.sequence);
  },[page,rows]);
  const observedReply = transcript.reduce<string|null>((last,[id,item]) => item.complete ? id : last,null);
  return <section aria-label="World conversation">
    <ol aria-label="Conversation messages" aria-live="polite">
      {transcript.map(([id,item]) => <li key={item.row?.key ?? id}>
        <p>{item.text}</p>
        <p>{item.answer ?? item.row?.preview}</p>
        {item.row && <ConversationDeliveryStatus row={item.row} owner={owner}/>}
      </li>)}
      {rows.map(row => row.saved ? null : <li key={row.key}>
        <p>{row.text}</p>
        <p>{row.preview}</p>
        <ConversationDeliveryStatus row={row} owner={owner}/>
      </li>)}
    </ol>
    {paused && !page && <button type="button" onClick={() => retry(n => n+1)}>Check conversation</button>}
    {drafts.composerDraftWarning && <p role="status">{drafts.composerDraftWarning}</p>}
    <ConversationComposer owner={owner} origin={origin} draftReader={draftReader}
      observedReply={observedReply} text={drafts.composerDrafts[draftKey] ?? ""}
      setText={value => drafts.setComposerDrafts(previous => ({...previous,[draftKey]:value}))}/>
  </section>;
}
