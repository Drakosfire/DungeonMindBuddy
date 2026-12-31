import {createContext, useContext, useEffect, useMemo, useState, type ReactNode} from "react";
import {createPortal} from "react-dom";
import {ConversationDock} from "../ui/ConversationDock";
import {AgentLauncher} from "./AgentLauncher";
import {WorldDockControls} from "./WorldDockControls";
import {SelectionDiscussionHost} from "./SelectionDiscussion";
import "./WorldConversationDock.css";

const ComposerSlot=createContext<HTMLElement|null|undefined>(undefined);

// Keep the form under its session's ownership, outside scrolling history.
export function DockComposer({children}:{children:ReactNode}) {
  const slot=useContext(ComposerSlot);
  if (slot===undefined) return children;
  return slot && createPortal(children,slot);
}

export function WorldConversationDock({reader,children,available,onOpen,prep=false}:{
  onOpen?:()=>void;
  prep?:boolean;
  reader:ReactNode;
  children:ReactNode;
  available:boolean;
}) {
  const [composer,setComposer]=useState<HTMLDivElement|null>(null);
  const [open,setOpen]=useState(false);
  const expanded=available && open;
  useEffect(()=>{if (expanded) onOpen?.();},[expanded,onOpen]);
  const controls=useMemo(()=>({expanded,setOpen}),[expanded]);
  return <WorldDockControls.Provider value={controls}>
    <SelectionDiscussionHost enabled={available}>{status=><ConversationDock className={prep ? "world-conversation-dock world-conversation-dock--prep" : "world-conversation-dock"} title="Conversation" conversationLabel="Conversation"
      reader={reader} readerLabel="Workspace" collapseMode="launcher" launcher={available && <div className="world-selection-launcher">
        <div role="status" aria-live="polite" aria-atomic="true" className="world-selection-status">
          {status && (status.open ? <button type="button" onClick={status.open}>{status.label}</button> : <span>{status.label}</span>)}
        </div>
        <AgentLauncher open={expanded} label="Open conversation" title="Ask DungeonBuddy" onOpen={()=>setOpen(true)}/>
      </div>}
      expanded={expanded} onExpandedChange={setOpen} fullscreenEnabled minHeight={280} minimumReaderHeight={prep ? 128 : 0}
      messages={<ComposerSlot.Provider value={composer}>{children}</ComposerSlot.Provider>}
      composer={<div ref={setComposer}/>}/>}</SelectionDiscussionHost>
  </WorldDockControls.Provider>;
}
