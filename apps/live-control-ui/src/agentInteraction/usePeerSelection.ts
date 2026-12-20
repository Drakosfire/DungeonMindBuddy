import {useLayoutEffect,useRef,useState} from "react";
import {openConversation} from "../api/conversationLibraryApi";
import {clientKey,type Row} from "./conversationController";

export type PeerSelection = {
  key:string;
  snapshot:Awaited<ReturnType<typeof openConversation>>;
  restoreFocus:boolean;
};

// The channel carries no authority or user data. Only this tab's authenticated
// history can supply a newer destination, and only for future gestures.
export function usePeerSelection(world:string, revision:number|undefined, idle:boolean,
    rows:readonly Row[], announce:boolean, install:(selection:PeerSelection)=>void) {
  const channel=useRef<BroadcastChannel | undefined>(undefined);
  const [hint,invalidate]=useState(0);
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
    if (!idle || revision===undefined || hint===handled.current) return;
    const abort=new AbortController();
    const timer=setTimeout(()=>abort.abort(),10_000);
    void openConversation(world,abort.signal).then(snapshot=>{
      if (abort.signal.aborted) return;
      handled.current=hint;
      if (snapshot.pointer_revision>revision)
        latest.current({key:clientKey(),snapshot,restoreFocus:false});
    }).catch(()=>{
      // A failed optional read cannot retire this owner or block typing.
    }).finally(()=>clearTimeout(timer));
    return ()=>{clearTimeout(timer);abort.abort();};
  },[world,revision,idle,hint,rows]);
}
