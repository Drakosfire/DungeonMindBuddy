import {useEffect,useMemo,useState,useSyncExternalStore} from "react";
import {getNativeGraphAccessGeneration} from "../api/liveTransport";
import {subscribeReadWave} from "../api/inFlightReads";
import {WORLD_GRAPH_REVISION_COMMITTED_EVENT} from "../worldGraph/worldGraphRevisionEvents";
import {roster,type Catalog,type Snapshot} from "../players/api";
import type {CombatEncounterDraft,CombatEntity} from "./combatTypes";
import {getWorldCombatCorpusSheet} from "./combatApi";
import {isCombatantInAction} from "./combatTurn";

// Each cell belongs to one mounted encounter and exact source. Failed reads
// leave it empty so the next deliberate inspection can retry immediately.
export function cell<T>(load:()=>Promise<T>){
  let value:T|undefined;
  let pending:Promise<T>|undefined;
  return {
    peek:()=>value,
    read(){
      if(value!==undefined)return Promise.resolve(value);
      return pending??=Promise.resolve().then(load).then(result=>value=result)
        .finally(()=>{pending=undefined});
    },
  };
}
export type Cell<T>=ReturnType<typeof cell<T>>;
type Pin=NonNullable<CombatEntity["player_sheet"]>;
export type Paper={catalog:Catalog;record:Snapshot};

export async function pinnedPaper(world:string,pin:Pin):Promise<Paper>{
  const catalog=await roster(world,pin.pc_id);
  const record=catalog.sheets.find(s=>s.pc_id===pin.pc_id&&s.revision===pin.revision&&s.operation_id===pin.operation_id);
  if(!record||catalog.native_world_id!==pin.native_world_id)throw Error("Pinned sheet unavailable");
  return {record,catalog};
}

type Scope={worldId:string;encounterId:string};
type Source={id:string;paper?:Cell<Paper>;corpus?:Cell<string>};
function describe(actor:CombatEntity,world?:string,scope?:Scope){
  if(world&&actor.player_sheet)return {id:actor.id,pin:actor.player_sheet};
  const artifact=actor.statblock_artifact_id,sha=actor.corpus_fingerprint;
  if(scope&&!actor.mechanics_snapshot&&!actor.companion_card&&actor.source==="imported"&&
      artifact?.startsWith("artifact:worldbuilding:")&&sha)return {id:actor.id,artifact,sha};
  return {id:actor.id};
}

export function useEncounterSources(draft:CombatEncounterDraft,world?:string,scope?:Scope,preload=false){
  const access=useSyncExternalStore(subscribeReadWave,getNativeGraphAccessGeneration);
  const [refresh,bump]=useState(0);
  useEffect(()=>{
    const reset=()=>bump(n=>n+1);
    const resume=()=>{if(!document.hidden)reset();};
    window.addEventListener(WORLD_GRAPH_REVISION_COMMITTED_EVENT,reset);
    document.addEventListener("visibilitychange",resume);
    return ()=>{
      window.removeEventListener(WORLD_GRAPH_REVISION_COMMITTED_EVENT,reset);
      document.removeEventListener("visibilitychange",resume);
    };
  },[]);
  // HP, notes, initiative changes and turn saves do not change printed facts.
  const descriptions=draft.entities.map(actor=>describe(actor,world,scope)).sort((a,b)=>a.id.localeCompare(b.id));
  const key=JSON.stringify([access,refresh,world,scope?.worldId,scope?.encounterId,descriptions]);
  const sources=useMemo(()=>{
    const map=new Map<string,Source>();
    for(const {id,pin,artifact,sha} of descriptions){
      if(pin&&world)map.set(id,{id,paper:cell(()=>pinnedPaper(world,pin))});
      else if(artifact&&sha&&scope)map.set(id,{id,corpus:cell(()=>getWorldCombatCorpusSheet(
        scope.worldId,scope.encounterId,id,artifact,sha,new AbortController().signal))});
    }
    return map;
  },[key]);
  const active=draft.entities.filter(isCombatantInAction);
  const first=Math.max(0,active.findIndex(a=>a.id===draft.active_turn_entity_id));
  const ordered=[...active.slice(first),...active.slice(0,first)].map(a=>a.id);
  const order=JSON.stringify(ordered);
  useEffect(()=>{
    if(!preload)return;
    let stopped=false;
    const queue=ordered.map(id=>sources.get(id));
    async function worker(){
      while(queue.length&&!stopped&&access===getNativeGraphAccessGeneration()){
        const source=queue.shift();
        const read=source?.paper??source?.corpus;
        if(read)try{await read.read();}catch{/* Foreground reads own recovery. */}
      }
    }
    // Two background lanes. A manual selection can always jump the queue.
    void worker();void worker();
    return ()=>{stopped=true;};
  },[sources,order,preload,access]);
  return {key,sources,ordered,order};
}

export function useSource<T>(source?:Cell<T>):{value?:T;error?:string}{
  const [answer,set]=useState<{source:Cell<T>;value?:T;error?:string}>();
  useEffect(()=>{
    if(!source||source.peek()!==undefined){set(undefined);return;}
    let current=true;
    void source.read().then(value=>{if(current)set({source,value});},
      error=>{if(current)set({source,error:String(error)});});
    return ()=>{current=false;};
  },[source]);
  return source&&answer?.source===source?answer:{value:source?.peek()};
}
