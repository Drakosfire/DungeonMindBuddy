import {useEffect,useState,useSyncExternalStore} from "react";
import {getNativeGraphAccessGeneration} from "../api/liveTransport";
import {subscribeReadWave} from "../api/inFlightReads";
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
    clear(){pending=undefined;value=undefined;},
    read(){
      if(value!==undefined)return Promise.resolve(value);
      if(pending)return pending;
      const next:Promise<T>=Promise.resolve().then(load).then(result=>{
        if(pending===next)value=result;
        return result;
      }).finally(()=>{if(pending===next)pending=undefined;});
      return pending=next;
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
type Source={identity:string;paper?:Cell<Paper>;corpus?:Cell<string>};
function describe(actor:CombatEntity,world?:string,scope?:Scope){
  if(world&&actor.player_sheet)return {id:actor.id,pin:actor.player_sheet};
  const artifact=actor.statblock_artifact_id,sha=actor.corpus_fingerprint;
  if(scope&&!actor.mechanics_snapshot&&!actor.companion_card&&actor.source==="imported"&&
      artifact?.startsWith("artifact:worldbuilding:")&&sha)return {id:actor.id,artifact,sha};
  return {id:actor.id};
}

export function useEncounterSources(draft:CombatEncounterDraft,world?:string,scope?:Scope,preload=false){
  const access=useSyncExternalStore(subscribeReadWave,getNativeGraphAccessGeneration);
  // HP, notes, initiative changes and turn saves do not change printed facts.
  const descriptions=draft.entities.map(actor=>describe(actor,world,scope)).sort((a,b)=>a.id.localeCompare(b.id));
  const key=JSON.stringify([access,world,scope?.worldId,scope?.encounterId]);
  const signature=JSON.stringify([key,descriptions]);
  function build(previous?:Map<string,Source>){
    const map=new Map<string,Source>();
    for(const {id,pin,artifact,sha} of descriptions){
      const identity=JSON.stringify([key,id,pin,artifact,sha]);
      const existing=previous?.get(id);
      if(existing?.identity===identity)map.set(id,existing);
      else if(pin&&world)map.set(id,{identity,paper:cell(()=>pinnedPaper(world,pin))});
      else if(artifact&&sha&&scope)map.set(id,{identity,corpus:cell(()=>getWorldCombatCorpusSheet(
        scope.worldId,scope.encounterId,id,artifact,sha,new AbortController().signal))});
    }
    return {signature,sources:map};
  }
  const [bank,replace]=useState(()=>build());
  const current=bank.signature===signature?bank:build(bank.sources);
  if(current!==bank)replace(current);
  const {sources}=current;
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
  // Join a miss even if preparation finishes between render and this effect.
  const rendered=source?.peek();
  useEffect(()=>{
    if(!source||rendered!==undefined){set(undefined);return;}
    let current=true;
    void source.read().then(value=>{if(current)set({source,value});},
      error=>{if(current)set({source,error:String(error)});});
    return ()=>{current=false;};
  },[source]);
  return source&&answer?.source===source?answer:{value:rendered};
}
