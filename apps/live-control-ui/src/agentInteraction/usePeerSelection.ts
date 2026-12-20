import {useLayoutEffect,useRef,useState} from "react";
import {observeRecovery} from "./recoverySchedule";
import {openConversation} from "../api/conversationLibraryApi";
import {clientKey,type Row} from "./conversationController";

export type PeerSelection = {
  key:string;
  snapshot:Awaited<ReturnType<typeof openConversation>>;
  restoreFocus:boolean;
  retained?:boolean;
};

// The channel carries no authority or user data. Only this tab's authenticated
// history can supply a newer destination, and only for future gestures.
export function usePeerSelection(world:string, revision:number|undefined, idle:boolean,
    rows:readonly Row[], announce:boolean, install:(selection:PeerSelection)=>void) {
  const channel=useRef<BroadcastChannel | undefined>(undefined);
  const [hint,invalidate]=useState(0);
  const refused=rows.filter(row=>row.refused).length;
  const handled=useRef(0);
  const announced=useRef(false);
  const latest=useRef(install);
  useLayoutEffect(()=>{latest.current=install;});

  useLayoutEffect(()=>{
    try {
      const peer=new BroadcastChannel("buddy-conversation-selection");
      channel.current=peer;
      peer.onmessage=event=>{if (event.data==="refresh") invalidate(n=>n+1);};
      return ()=>{channel.current=undefined;peer.close();};
    } catch { /* Peer hints are optional. Admission still verifies the pointer. */ }
  },[world]);

  useLayoutEffect(()=>{
    if (!announce || announced.current) return;
    announced.current=true;
    try { channel.current?.postMessage("refresh"); } catch { /* Best effort only. */ }
  },[announce]);

  useLayoutEffect(()=>{
    const version=hint+refused;
    if (!idle || revision===undefined || version===handled.current) return;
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
        const snapshot=await openConversation(world,abort.signal);
        abort.signal.throwIfAborted();
        handled.current=version;
        stop?.();
        if (snapshot.pointer_revision>originalRevision)
          latest.current({key:clientKey(),snapshot,restoreFocus:false});
      } catch {
        // Retry a known conflict on the existing bounded, read-only schedule.
        if (live && refused) stop ??= observeRecovery(refresh,()=>{});
      } finally {
        pending=undefined;
        clearTimeout(timer);
      }
    }
    void refresh();
    return ()=>{live=false;stop?.();pending?.abort();};
  },[world,revision,idle,hint,rows,refused]);
}
