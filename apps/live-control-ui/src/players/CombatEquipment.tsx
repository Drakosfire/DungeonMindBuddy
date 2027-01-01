import {useContext,useState} from "react";
import {ItemHost} from "./ItemAction";
import type {Selection} from "./ActiveItems";
import {message} from "./api";
import {hasEquipment,useEquipment} from "../combat/DerivedArmor";

export type EquipmentRequest={actor:string;operation:string}&(
  {equipment:"apply";observation:Selection}|{equipment:"clear"|"undo"}
);

export function CombatEquipment({selection,revision}:{selection?:Selection;revision?:number}){
  const host=useContext(ItemHost);
  const [pending,wait]=useState<EquipmentRequest>();
  const [error,show]=useState("");
  const status=useEquipment(host?.actor.id??"");
  if(!host?.casting?.standard)return null;
  const actor=host.actor.id;
  const {send}=host.casting;
  const active=hasEquipment(host.draft,actor);
  const last=host.draft.mechanical_changes?.at(-1);
  const undo=last&&!last.undone&&last.actor===actor&&last.source==="equipment.observation"&&revision===last.revision+1?last.occurrence:null;
  if(!selection&&!active&&!undo)return null;

  async function change(request:EquipmentRequest){
    show("");wait(request);
    try{
      const reply=await send(request);
      if(reply.status!=="saved")throw Error("Refresh Inventory to check equipment.");
    }catch(e){show(message(e));}
    finally{wait(undefined);}
  }
  const summary=status?.stale?"Recheck equipment":!status?"Checking equipment…":
    Object.entries({AC:status.armor_class,Saves:status.saving_throw,Checks:status.ability_check})
      .filter(([,n])=>n!=null).map(([name,n])=>name+(n?" +"+n:" on sheet")).join(" · ");
  return <>
    <div className={selection?"inv-tools":"pc-inventory equipment-summary"}>
      {selection?<button type="button" disabled={!!pending} onClick={()=>void change({
        equipment:"apply",actor,operation:crypto.randomUUID(),observation:selection,
      })}>{active?"Replace bonuses":"Apply in Combat"}</button>:<>
        <small role="status">{active?summary:"Equipment bonuses cleared"}</small>
        {active&&<button type="button" disabled={!!pending} onClick={()=>void change({
          equipment:"clear",actor,operation:crypto.randomUUID(),
        })}>Clear bonuses</button>}
        {undo&&<button type="button" disabled={!!pending} aria-label="Undo equipment change" title="Undo equipment change"
          onClick={()=>void change({equipment:"undo",actor,operation:undo})}>↶</button>}
      </>}
    </div>
    {error&&<small role="alert">{error}</small>}
  </>;
}
