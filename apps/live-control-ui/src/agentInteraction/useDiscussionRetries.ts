import {useEffect, useState} from "react";
import {readRetryContext,type TurnRetryContext} from "../api/conversationRetryApi";
import {discussionSurfaces,type AgentConversationTurnProvenanceV1} from "../api/types";
import type {Origin} from "./conversationController";

export function discussionOrigin(source:AgentConversationTurnProvenanceV1):Origin|undefined {
  const surface=discussionSurfaces.find(value=>value===source.surface_id);
  if (surface && source.surface_resolution==="resolved" && typeof source.surface_instance_id==="string" && source.surface_instance_id.trim()
      && source.primary_work?.resolution==="absent" && source.primary_work.kind==null
      && !source.capability_reply && !source.direct_graph_write)
    return {surface,instance:source.surface_instance_id};
}

// Active history carries links for display only. Check failed discussions in
// batches without making the composer or ordinary history wait for the result.
export function useDiscussionRetries(world:string,conversation:string|null,ids:string[]) {
  const key=JSON.stringify([world,conversation,ids]);
  const [ready,setReady]=useState<{key:string; grants:Map<string,TurnRetryContext>}>();
  useEffect(()=>{
    if (!conversation) return;
    const abort=new AbortController();
    const [, , turns]:[string,string,string[]]=JSON.parse(key);
    const grants=new Map<string,TurnRetryContext>();
    async function load(thread:string) {
      for (let offset=0;offset<turns.length && !abort.signal.aborted;offset+=100) {
        try {
          const batch=await readRetryContext(world,thread,turns.slice(offset,offset+100),abort.signal);
          for (const [id,context] of batch) if (context?.eligible) grants.set(id,context);
        } catch { /* Missing permission never prevents discussion. */ }
      }
      if (turns.length && !abort.signal.aborted) setReady({key,grants});
    }
    void load(conversation);
    return ()=>abort.abort();
  },[world,conversation,key]);
  return ready?.key===key ? ready.grants : undefined;
}
