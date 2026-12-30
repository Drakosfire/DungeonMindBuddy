import {preloadSpellReference} from "../spells/reference";
import {createContext,useContext,useEffect,useMemo,useState} from "react";
import {WORLD_GRAPH_REVISION_COMMITTED_EVENT} from "../worldGraph/worldGraphRevisionEvents";
import {getNativeGraphAccessGeneration} from "../api/liveTransport";
import {companion,readCharacter,stagedOffer} from "../players/api";
import {EncounterInventory,checkedInventory} from "../players/Inventory";
import {canInspect} from "../players/Immediate";
import type {Casting} from "./AttackCast";
import type {CombatEncounterDraft} from "./combatTypes";
import type {AnyCombatRecord} from "./ManualCombatTypes";
import {readEncounterInventory} from "./combatApi";
import {cell,type Cell,type Paper,type useEncounterSources} from "./encounterSources";

type Bank=ReturnType<typeof useEncounterSources>;

// Only store returned data. Never retain dialogs, command closures with
// write authority, or draft edits in a background copy of the sheet.
function prepare(scope:string,id:string,paper:Cell<Paper>,saved:AnyCombatRecord,
    {directions,offers,allowances}:Pick<Casting,"directions"|"offers"|"allowances">,paid:boolean){
  const world=saved.world_id;
  const reading=cell(async()=>{
    const {catalog,record}=await paper.read();
    return readCharacter(world,catalog,record,false);
  });
  const inventory=cell(async()=>{
    const {record}=await paper.read();
    return checkedInventory(await readEncounterInventory(saved,record),saved);
  });
  // Without a time placement only the printed gear is available. The
  // allowance endpoint still supplies balances for the saved revision.
  const balance=!saved.placement&&allowances?cell(()=>allowances(id)):undefined;
  const actions=directions&&cell(async()=>{
    const result=await directions(id);
    if(result.status!=="directions")throw Error("Unexpected response");
    return result;
  });
  const summon=cell(async()=>{
    const {catalog,record}=await paper.read();
    return companion(world,catalog,record,new AbortController().signal);
  });
  const pool=paid?cell(async()=>{
    const {catalog,record}=await paper.read();
    return stagedOffer(world,catalog,record,new AbortController().signal);
  }):undefined;
  const spells=offers&&cell(async()=>{
    const saved=await reading.read();
    const version=saved?.reading.interpretation;
    if(version?.review!=="accepted")throw Error("Reading unavailable");
    return {version:version.version,rows:await offers(id,version.version)};
  });

  async function warm(current:()=>boolean){
    if(!current())return;
    await Promise.allSettled([saved.placement?inventory.read():balance?.read(),actions?.read(),(async()=>{
      const saved=await reading.read();
      if(!current()||saved?.reading.interpretation.review!=="accepted")return;
      await Promise.allSettled([summon.read(),pool?.read(),spells?.read()]);
    })()]);
  }
  return {id,scope,reading,inventory,balance,actions,summon,pool,spells,warm};
}
export const PreparedActor=createContext<ReturnType<typeof prepare>|undefined>(undefined);

export function usePreparedTurn(bank:Bank,draft:CombatEncounterDraft,world:string|undefined,
    casting:Casting|undefined,paid:boolean,pending:boolean|undefined){
  const encounter=useContext(EncounterInventory);
  const saved=encounter?.saved;
  const [refresh,renew]=useState(0);
  const [resumeVersion,resumeReads]=useState(0);
  useEffect(()=>{
    const reset=()=>renew(n=>n+1);
    window.addEventListener(WORLD_GRAPH_REVISION_COMMITTED_EVENT,reset);
    document.addEventListener("visibilitychange",resume);
    // Returning from another tab is a refresh hint, not a revision change.
    // Leave a ruling or portalled wizard intact until the GM closes it.
    let deferred:MutationObserver|undefined;
    function resume(){
      if(document.hidden)return;
      if(document.querySelector(".combat-player .turn-balances form, dialog.attack-wizard[open], .summon-panel, .attack-wizard.tracker-cast")){
        if(!deferred){
          deferred=new MutationObserver(resume);
          deferred.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:["open"]});
        }
        return;
      }
      deferred?.disconnect();
      deferred=undefined;
      resumeReads(n=>n+1);
    }
    return ()=>{
      deferred?.disconnect();
      window.removeEventListener(WORLD_GRAPH_REVISION_COMMITTED_EVENT,reset);
      document.removeEventListener("visibilitychange",resume);
    };
  },[]);
  // A cast callback is recreated on every draft edit. Its read identity
  // changes only with the saved revision, unlike the live mutation guard.
  const enabled=!!(saved&&saved.world_id===world&&casting&&!encounter?.run&&!pending);
  const version=JSON.stringify([enabled,saved?.world_id,saved?.encounter_id,saved?.revision,
    saved?.placement,casting?.key,!!casting?.directions,!!casting?.offers,!!casting?.allowances,paid,refresh,resumeVersion]);
  const prepared=useMemo(()=>{
    const actors=new Map<string,ReturnType<typeof prepare>>();
    if(enabled&&saved&&casting){
      for(const [id,{paper}] of bank.sources){
        if(paper)actors.set(id,prepare(version,id,paper,saved,casting,paid));
      }
    }
    return actors;
  },[version,bank.sources]);
  const available=bank.ordered.filter(id=>prepared.has(id)&&draft.entities.some(a=>a.id===id&&canInspect(a)));
  const order=JSON.stringify(available);
  useEffect(()=>{
    let live=true;
    const access=getNativeGraphAccessGeneration();
    const current=()=>live&&access===getNativeGraphAccessGeneration();
    // Limit speculative work to one participant at a time. Manual reads
    // join a pending cell directly without waiting for earlier participants.
    async function run(){
      for(const id of available){
        if(!current())break;
        try{
          const paper=await bank.sources.get(id)!.paper!.read();
          if(current()&&paper.record.sheet.spellcasting?.trim())preloadSpellReference();
        }
        catch{continue;}
        await prepared.get(id)!.warm(current);
      }
    }
    void run();
    return ()=>{live=false;};
  },[prepared,order]);
  return prepared;
}
