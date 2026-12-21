import {useLayoutEffect,useRef,useState} from "react";
import {observeRecovery} from "./recoverySchedule";
import {openConversation,readActiveSelection} from "../api/conversationLibraryApi";
import {clientKey,type Row} from "./conversationController";

export type PeerSelection = {
  key:string;
  snapshot:Awaited<ReturnType<typeof openConversation>>;
  restoreFocus:boolean;
  retained?:boolean;
};

const peerKey="buddy-conversation-selection";

// Either tab may lack BroadcastChannel. Signal those listeners too, but
// avoid a second history read when both tabs have the channel.
function notifyPeers(channel:BroadcastChannel|undefined) {
  let signal="refresh";
  if (channel) {
    try {
      channel.postMessage("refresh");
      signal="broadcast";
    } catch { /* Fall back to storage for all peers. */ }
  }
  try {
    localStorage.setItem(peerKey,signal);
    localStorage.removeItem(peerKey);
  } catch { /* Neither transport is required for admission. */ }
}

// The channel carries no authority or user data. Only this tab's authenticated
// history can supply a newer destination, and only for future gestures.
export function usePeerSelection(world:string, revision:number|undefined, idle:boolean,
    rows:readonly Row[], announce:boolean, install:(selection:PeerSelection)=>void) {
  const channel=useRef<BroadcastChannel | undefined>(undefined);
  const [hint,invalidate]=useState(0);
  const [returns,checkSelection]=useState(0);
  const checked=useRef(0);
  const refused=rows.filter(row=>row.refused).length;
  const handled=useRef(0);
  const announced=useRef(false);
  const latest=useRef(install);
  useLayoutEffect(()=>{latest.current=install;});

  useLayoutEffect(()=>{
    try {
      const peer=new BroadcastChannel(peerKey);
      channel.current=peer;
      peer.onmessage=event=>{if (event.data==="refresh") invalidate(n=>n+1);};
    } catch { /* Listen for the storage signal alone. */ }
    const onStorage=(event:StorageEvent)=>{
      if (event.key!==peerKey) return;
      if (event.newValue==="refresh" || (!channel.current && event.newValue==="broadcast"))
        invalidate(n=>n+1);
    };
    // The other tab can lose both notification transports. Check on
    // window return, never on an input focus or in the Send path.
    // A notified switch can remount this listener while the tab is away.
    let away=!document.hasFocus();
    const leave=()=>{away=true;};
    const resume=()=>{
      if (away) checkSelection(n=>n+1);
      away=false;
    };
    window.addEventListener("blur",leave);
    window.addEventListener("focus",resume);
    window.addEventListener("storage",onStorage);
    return ()=>{
      window.removeEventListener("blur",leave);
      window.removeEventListener("focus",resume);
      window.removeEventListener("storage",onStorage);
      channel.current?.close();
      channel.current=undefined;
    };
  },[world]);

  useLayoutEffect(()=>{
    if (!announce || announced.current) return;
    announced.current=true;
    notifyPeers(channel.current);
  },[announce]);

  useLayoutEffect(()=>{
    const version=hint+refused;
    const selectionOnly=version===handled.current;
    if (!idle || revision===undefined || (selectionOnly && returns===checked.current)) return;
    const originalRevision=revision;
    let live=true;
    let stop:(()=>void)|undefined;
    let pending:AbortController|undefined;
    async function refresh():Promise<undefined> {
      if (!live || pending) return;
      const abort=new AbortController();
      pending=abort;
      const timer=setTimeout(()=>abort.abort(),10_000);
      try {
        if (selectionOnly) {
          const selection=await readActiveSelection(world,abort.signal);
          abort.signal.throwIfAborted();
          if (selection.pointer_revision<=originalRevision) {
            checked.current=returns;
            return;
          }
        }
        const snapshot=await openConversation(world,abort.signal);
        abort.signal.throwIfAborted();
        checked.current=returns;
        handled.current=version;
        stop?.();
        if (snapshot.pointer_revision>originalRevision)
          latest.current({key:clientKey(),snapshot,restoreFocus:false});
      } catch {
        if (selectionOnly && live) checked.current=returns;
        // Retry a known conflict on the existing bounded, read-only schedule.
        if (!selectionOnly && live && refused) stop ??= observeRecovery(refresh,()=>{});
      } finally {
        pending=undefined;
        clearTimeout(timer);
      }
    }
    void refresh();
    return ()=>{live=false;stop?.();pending?.abort();};
  },[world,revision,idle,hint,rows,refused,returns]);
}
