import {DockComposer} from "./WorldConversationDock";
import {MessageReferences} from "./WorldMessageReferences";
import {useId,useLayoutEffect,useRef,type RefObject} from "react";
import type {createConversation, DraftReader, Origin, Row} from "./conversationController";

type Owner = ReturnType<typeof createConversation>;

/** The shell supplies its scoped draft. Admission has no editor or history dependency. */
export function ConversationComposer({owner, origin, text, setText, draftReader, references, picker, draftSwitch, onAccepted, restoreFocus, inputRef, observedReply = null}: {
  inputRef?:RefObject<HTMLTextAreaElement|null>;
  restoreFocus?:boolean;
  owner:Pick<Owner,"accept">;
  origin:Origin;
  draftReader?:DraftReader;
  references?:readonly import("../api/types").AuthoredReference[];
  picker?:{world:string;draftKey:string;open:boolean;setOpen:(value:boolean)=>void;change:(next:import("../api/types").AuthoredReference[])=>void};
  draftSwitch?:{label:string;activate:()=>void};
  onAccepted?:()=>void;
  text:string;
  setText:(value:string) => void;
  observedReply?:string|null;
}) {
  const local = useRef<HTMLTextAreaElement>(null);
  const input = inputRef ?? local;
  useLayoutEffect(() => {
    const node = input.current;
    if (!node || globalThis.CSS?.supports?.("field-sizing", "content")) return;
    let width = -1;
    const grow = () => {
      if (width === node.clientWidth) return;
      node.style.height = "auto";
      node.style.height = (node.scrollHeight + node.offsetHeight - node.clientHeight) + "px";
      width = node.clientWidth;
    };
    grow();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(grow);
    observer.observe(node);
    return () => observer.disconnect();
  }, [input, text]);
  const id=useId();
  const trigger=useRef<HTMLButtonElement>(null);
  const open=!!picker?.open;
  const setOpen=(value:boolean)=>{
    picker?.setOpen(value);
    if (!value) input.current?.focus({preventScroll:true});
  };
  return <DockComposer>
    {draftSwitch && <button type="button" onClick={draftSwitch.activate}>{draftSwitch.label}</button>}
    {picker && (open || !!references?.length) && <div className="world-composer-references" onKeyDown={event=>{
      if (open && event.key==="Escape") {
        event.preventDefault();
        event.stopPropagation();
        setOpen(false);
      }
    }}>
      <MessageReferences key={picker.draftKey} worldId={picker.world} label="Composer references"
        picker={{id,open,setOpen,trigger}} value={[...references??[]]} onChange={picker.change}/>
    </div>}
    <form className="world-plan-agent-conversation__composer" aria-label="Conversation composer"
    onSubmit={event => {
      event.preventDefault();
      const element = input.current;
      if (!element || !element.value.trim()) return;
      if (!owner.accept(element.value,origin,observedReply,{reader:draftReader,references})) return;
      // Consume this activation before another native submit can run.
      element.value = "";
      picker?.setOpen(false);
      if (onAccepted) onAccepted();
      else setText("");
      element.focus({preventScroll:true});
    }}>
    <textarea aria-label="Message DungeonBuddy" autoFocus={restoreFocus} rows={1} ref={input} value={text}
      placeholder="Message Buddy…"
      onChange={event => setText(event.currentTarget.value)}
      onKeyDown={event => {
        if (event.defaultPrevented || event.key !== "Enter" || event.shiftKey || event.ctrlKey
            || event.altKey || event.metaKey || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
        event.preventDefault();
        if (!event.repeat) event.currentTarget.form?.requestSubmit();
      }}/>
    <div className="world-plan-agent-conversation__composer-footer">
      {picker && <button ref={trigger} type="button" className="conversation-dock__icon-button" aria-label="@ Reference"
        title="References" aria-controls={open?id:undefined} aria-expanded={open} onClick={()=>setOpen(!open)}>@</button>}
      <button type="submit" aria-label="Send message" disabled={!text.trim()}>Send</button>
    </div>
  </form></DockComposer>;
}

function status(row:Row) {
  switch (row.observation) {
    case "queued": return "Waiting to send.";
    case "held": return "Kept in this tab while Buddy checks the conversation.";
    case "sending":
      if (row.preview?.trim()) return "Buddy is replying…";
      if (row.contextReady) return "Preparing a reply…";
      if (row.retrieval?.length) return "Gathering World context…";
      return row.retryDiscussion ? "Retrying reply…" : "Getting things ready…";
    case "cancelled": return "Cancelled before sending.";
    case "settled":
      if (row.refused) return "The conversation changed before this message could be sent.";
      if (row.retryFailure) return "That reply is no longer available to retry.";
      if (row.questionFailure === "stale") return "That question has already changed. No action was taken.";
      if (row.questionFailure === "denied") return "Buddy couldn’t use that answer here. No action was taken.";
      if (row.saved?.status === "failed") return "Buddy couldn’t finish this reply.";
      if (row.saved?.status === "interrupted") return "Buddy’s reply was interrupted.";
      return "Reply saved.";
    case "checking":
    case "uncertain":
      if (row.saved) {
        const received = "Message received.";
        if (row.recovery === "paused") return received + " Reply checks paused.";
        if (row.recovery === "timeout") return received + " The last reply check timed out.";
        if (row.recovery === "inaccessible" || row.recovery === "unseen") return received + " The reply is unavailable right now.";
        return received + " Checking for a reply…";
      }
      switch (row.recovery) {
        case "paused": return "Checks paused. Delivery is still unconfirmed.";
        case "timeout": return "The last check timed out. Delivery is still unconfirmed.";
        case "inaccessible": return "Buddy couldn’t check the saved reply.";
        case "unseen": return "No saved reply yet. Buddy is still checking.";
        default: return "Checking for a saved reply…";
      }
  }
}

export function ConversationDeliveryStatus({row,owner}: {
  row:Row;
  owner:Pick<Owner,"cancel"> & {check?:(key:string) => unknown};
}) {
  return <>
    <span role="status" className={row.saved?.status === "completed"
      || (row.observation === "sending" && row.preview?.trim()) ? "sr-only" : undefined}>
      {status(row)}{row.memoryOnly && " This tab may lose track of the reply on reload."}
    </span>
    {(row.observation === "queued" || row.observation === "held") &&
      <button type="button" onClick={() => owner.cancel(row.key)}>Cancel send</button>}
    {owner.check && (row.observation === "uncertain" || row.observation === "checking") &&
      <button type="button" onClick={() => void owner.check?.(row.key)}>Check reply</button>}
  </>;
}
