import {useState} from "react";
import {deferredComponent} from "../ui/deferredComponent";
import type {Row} from "./conversationController";

const LiveRetrieval = deferredComponent(() => import("../planSurface/components/BuddyLiveRetrieval"),
  "retrieval trail", {reloadAfterLoadFailure:false});

export function WorldLiveRetrieval({row}:{row:Row}) {
  const [choice,setChoice] = useState<boolean>();
  const [inspecting,setInspecting] = useState(false);
  const frames = row.retrieval ?? [];
  if (!frames.some(frame => frame.stage === "native_retrieval" || frame.stage === "hop" || frame.stage === "source"))
    return null;

  const live = row.observation === "sending" && !row.preview?.trim();
  const open = choice ?? (live || inspecting);
  return <details className="world-conversation-retrieval" data-conversation-progress="" open={open}>
    <summary onClick={event=>{event.preventDefault();setChoice(!open)}}>Retrieval trail</summary>
    {open && <div onFocus={()=>setInspecting(true)}
      onBlur={event=>{if (!event.currentTarget.contains(event.relatedTarget)) setInspecting(false)}}>
      <LiveRetrieval frames={frames} settled={!live} firstHopImmediately/>
    </div>}
  </details>;
}
