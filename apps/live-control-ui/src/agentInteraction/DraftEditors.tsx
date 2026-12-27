import {createContext, useContext, useLayoutEffect, useMemo, type ReactNode} from "react";
import type {ConversationDraftScope} from "../api/conversationDraftApi";

type Editor = { key:string; busy:boolean; close:()=>void };
const Editors = createContext<Set<Editor>|null>(null);

const Revisions = createContext<ReadonlyMap<string,number> | undefined>(undefined);

export function useDraftRevision(key:string) {
  return useContext(Revisions)?.get(key);
}

export function DraftEditors({children,revisions}:{children:ReactNode;revisions?:ReadonlyMap<string,number>}) {
  const editors = useMemo(()=>new Set<Editor>(),[]);
  return <Editors.Provider value={editors}>
    <Revisions.Provider value={revisions}>{children}</Revisions.Provider>
  </Editors.Provider>;
}

export function draftKey(scope:ConversationDraftScope) {
  return JSON.stringify([scope.worldId,scope.conversationId,scope.turnId,scope.draftNumber]);
}

// A producer and several receipts can expose the same editor. Keep one buffer.
function useDraftEditors() {
  const editors = useContext(Editors);
  return (key:string, self?:Editor) => {
    const peers = [...(editors ?? [])].filter(item=>item.key===key && item!==self);
    if (peers.some(item=>item.busy)) return false;
    peers.forEach(item=>item.close());
    return true;
  };
}

export function useNumberedEditor(key:string, busy:boolean, close:()=>void) {
  const editors=useContext(Editors);
  const claim=useDraftEditors();
  const self=useMemo(()=>({key,busy,close}),[key,busy,close]);
  useLayoutEffect(()=>{
    editors?.add(self);
    return ()=>{editors?.delete(self);};
  },[editors,self]);
  return ()=>claim(key,self);
}

export function useDraftUndo() {
  const editors=useContext(Editors);
  const claim=useDraftEditors();
  return (key:string)=>{
    if (!claim(key)) return null;
    const hold={key,busy:true,close:()=>{}};
    editors?.add(hold);
    return ()=>{editors?.delete(hold);};
  };
}
