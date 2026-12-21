import type {CombatEncounterDraft,CombatEntity} from './combatTypes';
import {isCombatantInAction} from './combatTurn';
import {beginEffect,endEffect} from './effectResolution';
import {groupCompanions} from './companions';

type Card=NonNullable<CombatEntity['companion_card']>;
export type Offer=Omit<Card,'effect_id'> & {
  occurrence:string; title:string; choice:string; variants:Card['lines']; ac:number; hp:number;
  rounds:number; concentration:boolean; duration:string; guidance:string;
  initiative:'after'; end_at_hp:number; export:string;
};
export type Cast={name:string; option:number; offer:Offer; replace?:string};
export type Commit=(before:CombatEncounterDraft,after:CombatEncounterDraft)=>boolean;

export function summon(draft:CombatEncounterDraft,actor:CombatEntity,cast:Cast){
  const {offer,option,replace}=cast;
  const name=cast.name.trim();
  const variant=offer.variants[option];
  if(!name||name.length>160||!variant)throw Error('Choose a name and an option.');
  if(!actor.player_sheet||actor.companion||!draft.entities.includes(actor)||!isCombatantInAction(actor))
    throw Error('Choose an active, top-level caster.');
  if(draft.entities.length>=100)throw Error('Encounter full.');
  if(draft.effects?.pending.length)throw Error('Resolve pending checks first.');
  if(offer.initiative!=='after'||offer.end_at_hp!==0)throw Error('Unsupported timing.');
  const id=crypto.randomUUID(),effect=crypto.randomUUID();
  const row:CombatEntity={
    id,name,order:draft.entities.length+1,team:'ally',source:'manual',init:actor.init,
    companion:{controller_id:actor.id,initiative:offer.initiative},
    companion_card:{kind:offer.kind,source:offer.source,definition:offer.definition,
      version:offer.version,effect_id:effect,lines:[...offer.lines,variant]},
    ac:offer.ac,hp:offer.hp,max_hp:offer.hp,temp_hp:0,defeated:false,conditions:[],tags:[],notes:'',
    statblock_path:null,statblock_artifact_id:null,statblock_title:null,corpus_fingerprint:null,
    world_identity:null,mechanics_snapshot:null,provenance:[],
  };
  const entities=[...draft.entities];
  entities.splice(entities.indexOf(actor)+1,0,row);
  const grouped=groupCompanions({...draft,entities:entities.map((e,i)=>({...e,order:i+1}))});
  return beginEffect(grouped,{id:effect,name:offer.title,source_id:actor.id,owner_id:null,
    concentration:offer.concentration,target_ids:[],summon_ids:[id],rounds_left:offer.rounds,
    notes:variant.label+' · '+offer.duration,instructions:[]},replace);
}

// Use the creation link only. A later unrelated effect can also reference the actor.
export function finishSummons(draft:CombatEncounterDraft,removed?:string){
  let next=draft;
  for(const row of draft.entities){
    const id=row.companion_card?.effect_id;
    if(!id || (removed!==row.id && !(typeof row.hp==='number'&&row.hp<=0))) continue;
    if(next.effects?.active.some(e=>e.id===id&&e.summon_ids.includes(row.id)))
      next=endEffect(next,id);
  }
  return next;
}
