import {useLayoutEffect,useMemo,useRef,useState} from "react";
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
  return {messages,more:!!cursor,load,error,loading,viewport,onScroll};
}
