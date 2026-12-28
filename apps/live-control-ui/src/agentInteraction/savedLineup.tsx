import {createContext,useContext,useLayoutEffect,useState,type ReactNode} from "react";
import type {Origin} from "./conversationController";

import type {SavedLineup} from "../api/buildConstructionStream";
type Card = {documentId:string;sceneId:string};
type Entry = SavedLineup & {worldId:string;card?:Card};
type Entries = ReadonlyMap<symbol,Entry>;
const Publish=createContext<((change:(old:Entries)=>Entries)=>void)|null>(null);
const Current=createContext<Entries>(new Map());

export function LineupProvider({children}:{children:ReactNode}) {
  const [entries,setEntries]=useState<Entries>(()=>new Map());
  return <Publish.Provider value={setEntries}><Current.Provider value={entries}>
    {children}
  </Current.Provider></Publish.Provider>;
}

export function usePublishLineup(worldId:string|null, saved?:SavedLineup|null, card?:Card) {
  const publish=useContext(Publish);
  const id=saved?.encounter_id, revision=saved?.revision;
  const documentId=card?.documentId, sceneId=card?.sceneId;
  useLayoutEffect(()=>{
    if(!publish || !worldId || !id || !revision || !Number.isSafeInteger(revision) || revision<1)return;
    const key=Symbol();
    publish(old=>new Map(old).set(key,{worldId,encounter_id:id,revision,
      ...(documentId && sceneId && {card:{documentId,sceneId}})}));
    return ()=>publish(old=>{const next=new Map(old);next.delete(key);return next;});
  },[publish,worldId,id,revision,documentId,sceneId]);
}

export function useSavedLineup(worldId:string, origin:Origin):SavedLineup|undefined {
  const entries=useContext(Current);
  const saved=origin.saved;
  if(origin.pendingScene)return;
  const matches=[...entries.values()].filter(entry=>{
    if(entry.worldId!==worldId)return false;
    if(!entry.card)return origin.surface==="workspace" && origin.instance==="admission-combat" && !saved;
    return origin.surface==="plan" && saved && "scene_saved" in saved && saved.scene_saved && !saved.text_selection
      && saved.work.object_id===entry.card.documentId && saved.playable_target?.id===entry.card.sceneId;
  });
  if(matches.length===1)return {encounter_id:matches[0].encounter_id,revision:matches[0].revision};
}
