import {useLayoutEffect,useRef,useState} from "react";
import {changeConversationLifecycle,readActiveSelection,type ResumeConversationCommand} from "../api/conversationLibraryApi";
import {runBulkConversationLifecycle,type BulkConversationPlan} from "./conversationBulkLifecycle";
import {clientKey,type Thread} from "./conversationController";
import {selectThread,type Selection} from "./conversationSelection";
import type {ConversationLibrary} from "./ConversationLibrary";
import type {ComponentProps} from "react";

type LibraryProps=ComponentProps<typeof ConversationLibrary>;

/** Each library write advances the World pointer, including actions on
 * archived threads. The transcript keeps its immutable baseline until close.
 * An uncertain write requires a separate read before the next dispatch. */
export function useWorldLibrary(world:string,thread:Thread|undefined,expanded:boolean,
    busy:boolean,select:(next:Selection)=>void) {
  const [open,setOpen]=useState(false);
  const [deleting,setDeleting]=useState(false);
  const [deleteFeedback,setDeleteFeedback]=useState<{message:string;retry:BulkConversationPlan|null}|null>(null);
  const deletingActive=useRef(false);
  const [updated,setUpdated]=useState<Thread>();
  const current=updated ?? thread;
  const receipt=useRef<Thread|undefined>(undefined);
  const pending=useRef<Promise<void>|undefined>(undefined);
  const uncertain=useRef<Parameters<typeof changeConversationLifecycle>|undefined>(undefined);
  const live=useRef(false);
  useLayoutEffect(()=>{
    live.current=true;
    return ()=>{live.current=false;};
  },[]);

  function close(){
    setOpen(false);
    const writing=pending.current;
    if (!receipt.current && !writing && !uncertain.current) return;
    // Closing during a write permits typing immediately. A peer selection
    // must still fail the independent active-history check before dispatch.
    select({key:clientKey(),verify:async signal=>{
      // Give a normal response time to arrive. A stalled response must
      // never keep a committed change hidden from all subsequent checks.
      if (writing && pending.current===writing) {
        let timer:ReturnType<typeof setTimeout>|undefined;
        try {
          await Promise.race([writing,new Promise<void>(resolve=>{timer=setTimeout(resolve,300);})]);
        } finally {clearTimeout(timer);}
      }
      signal.throwIfAborted();
      if (uncertain.current) {
        // Verify the destination only. Never infer a successful mutation
        // from a pointer, or replay an unacknowledged command on close.
        const [command,operation]=uncertain.current;
        const stillWriting=!!pending.current;
        const head=await readActiveSelection(world,signal);
        const before=command.expected_active_conversation_id;
        const after=operation!=="restore" && command.conversation_id===before ? null : before;
        const delta=head.pointer_revision-command.expected_pointer_revision;
        // An unrelated archive or restore cannot move the active thread.
        // The server still checks the verified revision at admission.
        if (((!stillWriting || before===after) && delta===0 && head.active_conversation_id===before)
            || (delta===1 && head.active_conversation_id===after)) {
          return {expected_pointer_revision:head.pointer_revision,
            expected_active_conversation_id:head.active_conversation_id};
        }
        throw new Error("The active conversation changed during the library operation");
      }
      const next=receipt.current ?? thread;
      if (!next) throw new Error("No verified library selection");
      return next;
    }});
  }
  useLayoutEffect(()=>{if (open && !expanded) close();},[open,expanded]);

  function change(...args:Parameters<typeof changeConversationLifecycle>){
    uncertain.current=args;
    // A stalled bulk request must release the dialog. A timeout is an
    // unknown result, never permission to advance to the next target.
    const controller=new AbortController();
    let timer:ReturnType<typeof setTimeout>|undefined;
    const submitted=Promise.race([
      changeConversationLifecycle(args[0],args[1],controller.signal),
      new Promise<never>((_,reject)=>{
        timer=setTimeout(()=>{
          reject(new Error("Conversation action unconfirmed"));
          controller.abort();
        },10_000);
      }),
    ]).finally(()=>clearTimeout(timer));
    const observing=submitted.then(result=>{
      const next={expected_pointer_revision:result.pointer_revision,
        expected_active_conversation_id:result.active_conversation_id};
      receipt.current=next;
      if (live.current) setUpdated(next);
      uncertain.current=undefined;
    },()=>undefined);
    pending.current=observing;
    void observing.then(()=>{if (pending.current===observing) pending.current=undefined;});
    return submitted;
  }
  async function deleteActive(retry?:BulkConversationPlan) {
    const active=thread?.expected_active_conversation_id;
    if (!active || busy || open || deletingActive.current || pending.current || !live.current
        || (retry && (retry !== deleteFeedback?.retry || retry.worldId!==world || retry.pointer.activeId!==active))
        || (!retry && (uncertain.current || deleteFeedback?.retry))) return;

    // Capture the conversation shown by this owner. A peer changing the
    // pointer must produce a conflict, even if the new chat is already visible elsewhere.
    const plan:BulkConversationPlan=retry ?? {worldId:world,operation:"delete",
      pointer:{revision:thread.expected_pointer_revision,activeId:active},
      targets:[{conversationId:active,title:"",commandId:clientKey()}]};
    deletingActive.current=true;
    setDeleting(true);
    setDeleteFeedback(null);
    try {
      const result=await runBulkConversationLifecycle(plan,()=>live.current,change);
      if (!live.current) return;
      const next=receipt.current;
      if (result.applied.length===1 && next) {
        const focus=document.activeElement;
        const restoreFocus=focus===document.body || Boolean(focus?.closest(".world-conversation-dock .conversation-dock__conversation"));
        select({key:clientKey(),restoreFocus,verify:async()=>next});
      } else {
        if (result.failed.length) uncertain.current=undefined;
        setDeleteFeedback({message:result.failed[0]?.reason ?? "Buddy couldn’t confirm deletion.",
          retry:result.retry});
      }
    } finally {
      deletingActive.current=false;
      if (live.current) setDeleting(false);
    }
  }

  function refreshActive() {
    select({key:clientKey(),restoreFocus:expanded,verify:async signal=>{
      const head=await readActiveSelection(world,signal);
      return {expected_active_conversation_id:head.active_conversation_id,
        expected_pointer_revision:head.pointer_revision};
    }});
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
  return {open,show:()=>{if (!deletingActive.current) setOpen(true);},props,
    deleteActive,refreshActive,deleting,deleteFeedback,
    canDelete:!deleting && !busy && !open && !uncertain.current && !deleteFeedback?.retry && !!thread?.expected_active_conversation_id};
}
