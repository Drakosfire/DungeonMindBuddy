import {useLayoutEffect,useRef,useState} from "react";
import {changeConversationLifecycle,type ResumeConversationCommand} from "../api/conversationLibraryApi";
import {runBulkConversationLifecycle} from "./conversationBulkLifecycle";
import {clientKey,type Thread} from "./conversationController";
import {selectThread,type Selection} from "./conversationSelection";
import type {ConversationLibrary} from "./ConversationLibrary";
import type {ComponentProps} from "react";

type LibraryProps=ComponentProps<typeof ConversationLibrary>;

/** Each library write advances the World pointer, including actions on
 * archived threads. The transcript keeps its immutable baseline until close.
 * Only a verified receipt can supply a replacement destination. */
export function useWorldLibrary(world:string,thread:Thread|undefined,expanded:boolean,
    busy:boolean,select:(next:Selection)=>void) {
  const [open,setOpen]=useState(false);
  const [updated,setUpdated]=useState<Thread>();
  const current=updated ?? thread;
  const receipt=useRef<Thread|undefined>(undefined);
  const pending=useRef<Promise<void>|undefined>(undefined);
  const live=useRef(false);
  useLayoutEffect(()=>{
    live.current=true;
    return ()=>{live.current=false;};
  },[]);

  function close(){
    setOpen(false);
    const writing=pending.current;
    if (!receipt.current && !writing) return;
    // Closing during a write permits typing immediately. A peer selection
    // must still fail the independent active-history check before dispatch.
    select({key:clientKey(),verify:async signal=>{
      await writing;
      signal.throwIfAborted();
      const next=receipt.current ?? thread;
      if (!next) throw new Error("No verified library selection");
      return next;
    }});
  }
  useLayoutEffect(()=>{if (open && !expanded) close();},[open,expanded]);

  function change(...args:Parameters<typeof changeConversationLifecycle>){
    const submitted=changeConversationLifecycle(...args);
    const observing=submitted.then(result=>{
      const next={expected_pointer_revision:result.pointer_revision,
        expected_active_conversation_id:result.active_conversation_id};
      receipt.current=next;
      if (live.current) setUpdated(next);
    },()=>undefined);
    pending.current=observing;
    void observing.then(()=>{if (pending.current===observing) pending.current=undefined;});
    return submitted;
  }
  async function resume(command:ResumeConversationCommand){
    if (!current) throw new Error("No verified library selection");
    select(selectThread(world,current,command));
  }
  const props:LibraryProps={
    worldId:world,onClose:close,
    pointer:current && {revision:current.expected_pointer_revision,activeId:current.expected_active_conversation_id},
    continueDisabledReason:!current ? "Checking the current conversation." : null,
    lifecycleDisabledReason:busy ? "A reply is still in progress." : !current ? "Checking the current conversation." : null,
    deleteDisabledReason:busy ? "A reply is still in progress." : !current ? "Checking the current conversation." : null,
    onContinue:resume,
    onLifecycle:async (command,operation)=>{await change(command,operation);},
    onBulkLifecycle:(plan,isCurrent)=>runBulkConversationLifecycle(plan,isCurrent,change),
  };
  return {open,show:()=>setOpen(true),props};
}
