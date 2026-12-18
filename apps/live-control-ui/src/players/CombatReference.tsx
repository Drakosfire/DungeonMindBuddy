import {useEffect,useState} from "react";
import type {CombatEntity} from "../combat/combatTypes";
import {readCharacter,roster,type SavedReading} from "./api";
import {ReadingView} from "./Reading";

type Pin=NonNullable<CombatEntity["player_sheet"]>;
export function CombatReference({world,pin}:{world:string;pin:Pin}){
  const [open,show]=useState(false);
  return <section>
    <button type="button" aria-expanded={open} onClick={()=>show(!open)}>
      {open?"Hide":"Show"} sheet reference · v{pin.revision}
    </button>
    {open&&<Reference key={JSON.stringify([world,pin.native_world_id,pin.pc_id,pin.operation_id,pin.revision])}
      world={world} pin={pin}/>}
  </section>;
}

function Reference({world,pin}:{world:string;pin:Pin}){
  const [result,set]=useState<SavedReading|string>();
  const {native_world_id,pc_id,operation_id,revision}=pin;
  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    async function load(){
      const history=await roster(world,pc_id);
      if(signal.aborted)return;
      const sheet=history.sheets.find(row=>row.operation_id===operation_id&&row.pc_id===pc_id&&row.revision===revision);
      if(!sheet||history.native_world_id!==native_world_id)throw Error();
      const saved=await readCharacter(world,history,sheet,false,signal);
      if(!signal.aborted)set(saved??"No accepted reading for this revision. Review it in Players.");
    }
    void load().catch(()=>{if(!signal.aborted)set("Pinned sheet unavailable. Close and reopen the reference to retry.");});
    return ()=>controller.abort();
  },[world,native_world_id,pc_id,operation_id,revision]);
  if(!result||typeof result==="string")return <p role="status">{result??"Loading pinned sheet…"}</p>;
  return <div className="pc-combat-reference">
    <p>Printed limits only. Remaining uses are unknown. This view spends nothing.</p>
    <ReadingView {...result}/>
  </div>;
}
