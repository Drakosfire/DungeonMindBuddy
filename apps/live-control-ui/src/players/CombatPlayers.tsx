import type {CombatEntity} from "../combat/combatTypes";
import {type Snapshot} from "./api";

export function playerActor(record:Snapshot, nativeWorld:string):CombatEntity {
  const p=record.sheet;
  return {
    id:crypto.randomUUID(),name:p.name.slice(0,160).trim(),order:1,team:"pc",source:"manual",
    hp:p.current_hp??p.max_hp,max_hp:p.max_hp,ac:p.ac,init:null,temp_hp:0,defeated:false,
    conditions:[],tags:[],notes:"",statblock_path:null,statblock_artifact_id:null,
    statblock_title:null,corpus_fingerprint:null,world_identity:null,mechanics_snapshot:null,provenance:[],
    player_sheet:{native_world_id:nativeWorld,pc_id:record.pc_id,revision:record.revision,
      operation_id:record.operation_id,initiative_bonus:p.initiative},
  };
}

export function handoff(world:string){
  const query=new URLSearchParams(window.location.search);
  return query.get("world")===world?query.get("playerSheet"):null;
}
