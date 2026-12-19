import {useLayoutEffect,useMemo,useRef,useState} from "react";
import {terminal} from "./conversationController";
import {observeRecovery} from "./recoverySchedule";
import {readActiveConversationMessages,validateMessageLinks,type ActiveConversationMessages} from "../api/conversationLibraryApi";

// The caller is keyed to a single selection. Keep older pages independent
// of both live rows and the latest-page poll for previously running replies.
export function useEarlierMessages(world:string,updates:readonly unknown[],page?:ActiveConversationMessages) {
  const [older,setOlder] = useState<ActiveConversationMessages[]>([]);
  const [loading,setLoading] = useState(false);
  const [error,setError] = useState(false);
  const pending = useRef<AbortController | undefined>(undefined);
  const viewport = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  const anchor = useRef<{element:Element;top:number} | undefined>(undefined);
  const cursor = (older[0] ?? page)?.next_before_sequence;
  const messages = useMemo(() => [...older.flatMap(p => p.messages),...page?.messages ?? []],[older,page]);
  const olderIds = useMemo(() => new Set(older.flatMap(p => p.messages.map(m => m.turn_id))),[older]);
  const [paused,setPaused] = useState(false);
  const [retry,check] = useState(0);
  // Rotate one bounded read across pages with unfinished turns. Changes
  // to terminal status retire the page, ordinary polling cannot reset cadence.
  const cursors = older.filter(part => part.messages.some(row => !terminal(row.status)))
    .map(part => part.messages.at(-1)!.sequence + 1).join(",");
  const revision = page?.pointer_revision;
  const thread = page?.conversation_id;
  useLayoutEffect(() => {
    if (!cursors || !thread) return;
    const boundaries = cursors.split(",").map(Number);
    let index = 0;
    let active = true;
    let reading:AbortController | undefined;
    setPaused(false);
    const stop = observeRecovery(async ():Promise<undefined> => {
      const before = boundaries[index++ % boundaries.length]!;
      const abort = new AbortController();
      reading = abort;
      const timeout = setTimeout(() => abort.abort(),10_000);
      try {
        const fresh = await Promise.race([
          readActiveConversationMessages(world,before,abort.signal),
          new Promise<never>((_,reject) => abort.signal.addEventListener("abort",() => reject(abort.signal.reason),{once:true})),
        ]);
        if (!active || abort.signal.aborted || fresh.conversation_id !== thread || fresh.pointer_revision !== revision) return;
        const byId = new Map(fresh.messages.map(item => [item.turn_id,item]));
        setOlder(pages => pages.map(part => ({...part,messages:part.messages.map(item => {
          const next = byId.get(item.turn_id);
          if (!next || terminal(item.status) || next.revision < item.revision
              || next.idempotency_key !== item.idempotency_key || next.sequence !== item.sequence
              || next.user_text !== item.user_text) return item;
          return next;
        })})));
      } catch { /* The bounded schedule owns the next read. */ }
      finally { clearTimeout(timeout); }
    },setPaused);
    return () => {active = false;stop();reading?.abort();};
  },[cursors,thread,revision,world,retry]);
  useLayoutEffect(() => () => {
    pending.current?.abort();
    pending.current = undefined;
  },[]);
  function onScroll() {
    const node = viewport.current;
    if (node) following.current = node.scrollHeight - node.clientHeight - node.scrollTop <= 4;
  }
  useLayoutEffect(() => {
    const saved = anchor.current;
    anchor.current = undefined;
    const node = viewport.current;
    if (!node) return;
    if (saved && node.contains(saved.element)) {
      node.scrollTop += saved.element.getBoundingClientRect().top - saved.top;
      onScroll();
    } else if (following.current) node.scrollTop = Math.max(0,node.scrollHeight - node.clientHeight);
  },[older,page,updates]);

  async function load() {
    if (!page || !cursor || pending.current) return;
    const request = new AbortController();
    pending.current = request;
    setLoading(true);
    setError(false);
    const timeout = setTimeout(() => request.abort(),10_000);
    try {
      const previous = await Promise.race([
        readActiveConversationMessages(world,cursor,request.signal),
        new Promise<never>((_,reject) => request.signal.addEventListener("abort",() => reject(request.signal.reason),{once:true})),
      ]);
      if (pending.current !== request || request.signal.aborted) return;
      validateMessageLinks([...previous.messages,...messages]);
      if (page.conversation_id !== previous.conversation_id || page.pointer_revision !== previous.pointer_revision)
        throw new Error("Earlier messages do not belong to this selection");
      const element = viewport.current?.querySelector("ol > li");
      if (element) anchor.current = {element,top:element.getBoundingClientRect().top};
      setOlder(current => [previous,...current]);
    } catch {
      if (pending.current === request) setError(true);
    } finally {
      clearTimeout(timeout);
      if (pending.current === request) {
        pending.current = undefined;
        setLoading(false);
      }
    }
  }
  return {messages,olderIds,paused:paused && !!cursors,check:()=>check(n=>n+1),more:!!cursor,load,error,loading,viewport,onScroll};
}
