import {createContext, useMemo, useRef, useState, type ReactNode} from "react";
import type {SelectedPassage} from "../api/selectedPassage";

type SendSelection = (world:string, text:string, passage:SelectedPassage)=>boolean;
type SelectionStatus = {label:string; open?:()=>void};

export const SelectionDiscussion = createContext<{
  send:SendSelection;
  bind:(accept:SendSelection)=>()=>void;
  report:(status:SelectionStatus|null)=>void;
} | null>(null);

export function SelectionDiscussionHost({enabled,children}:{enabled:boolean;children:(status:SelectionStatus|null)=>ReactNode}) {
  const current=useRef<SendSelection|null>(null);
  const [status,report]=useState<SelectionStatus|null>(null);
  const bridge=useMemo(()=>({
    send:(world:string,text:string,passage:SelectedPassage)=>current.current?.(world,text,passage) ?? false,
    bind(accept:SendSelection) {
      current.current=accept;
      return ()=>{if (current.current===accept) current.current=null;};
    },
    report,
  }),[]);
  return <SelectionDiscussion.Provider value={enabled ? bridge : null}>{children(enabled ? status : null)}</SelectionDiscussion.Provider>;
}

export function PassageAttachment({passage}:{passage:SelectedPassage}) {
  return <details className="conversation-selected-passage">
    <summary>{passage.title ? "Selected passage · "+passage.title : "Selected passage"}</summary>
    <blockquote>{passage.text}</blockquote>
  </details>;
}
