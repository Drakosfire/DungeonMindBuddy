import {SummonAction,type ActionProps} from "../combat/SummonAction";
import {useEffect,useState} from "react";
import type {CombatEntity} from "../combat/combatTypes";
import {roster,type Catalog,type Snapshot} from "./api";
import {SheetView} from "./SheetView";
import "./players.css";

type Pin=NonNullable<CombatEntity["player_sheet"]>;
export function CombatPlayerSheet({world,pin,...action}:{world:string;pin:Pin}&ActionProps){
  const [data,set]=useState<{catalog:Catalog;record:Snapshot}|null>();
  useEffect(()=>{
    let stale=false;
    void roster(world,pin.pc_id).then(catalog=>{
      const record=catalog.sheets.find(s=>s.pc_id===pin.pc_id&&s.revision===pin.revision&&s.operation_id===pin.operation_id);
      if(!stale)set(record&&catalog.native_world_id===pin.native_world_id?{record,catalog}:null);
    }).catch(()=>{if(!stale)set(null);});
    return ()=>{stale=true;};
  },[world,pin.pc_id,pin.revision,pin.operation_id,pin.native_world_id]);
  if(!data)return <p role="status">{data===null?"Pinned sheet unavailable. Reopen to retry.":"Opening player sheet…"}</p>;
  return <div className="pc combat-player"><SummonAction {...action} world={world} catalog={data.catalog} record={data.record}/>
    <SheetView sheet={data.record.sheet}/></div>;
}
