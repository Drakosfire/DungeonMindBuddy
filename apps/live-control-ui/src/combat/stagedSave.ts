import type {CombatEncounterDraft as Draft,CombatEntity} from './combatTypes';
import type {OngoingEffect} from './ongoingEffects';
import {beginEffect,withEffects} from './effectResolution';
import {isCombatantInAction} from './combatTurn';

export type Receipt={native:string;pc:string;actor:string;pool:string;sequence:number;
  starting:number;remaining:number;reading:string;operation:'cast'|'rest'|'set'};
export type SaveCard={name:string;occurrence:string;version:string;sequence:number;remaining:number|null;
  pool:{id:string;level:number;label:string;capacity:number;refresh:string};
  dc:number;save:string;rounds:number;concentration:boolean;initial:string;final:string;
  ends_on_damage:boolean;guidance:string;description:string;repeat:'target.end'};
export type Spend=(before:Draft,after:Draft,cast:boolean)=>Promise<void>;

export function applyPool(draft:Draft,actor:CombatEntity,card:SaveCard,operation:Receipt['operation'],
  count:number,targets:string[]=[],replace?:string){
  const pin=actor.player_sheet;
  if(!pin||!draft.entities.includes(actor)||actor.companion)throw Error('Reopen the original caster.');
  const starting=card.remaining??count;
  const remaining=operation==='cast'?starting-1:operation==='rest'?card.pool.capacity:count;
  if(![starting,remaining].every(n=>Number.isInteger(n)&&n>=0&&n<=card.pool.capacity))
    throw Error('Check remaining slots.');
  const receipt:Receipt={native:pin.native_world_id,pc:pin.pc_id,pool:card.pool.id,
    actor:actor.id,reading:card.version,operation,sequence:card.sequence+1,starting,remaining};
  const pools=(draft.pools??[]).filter(r=>r.native!==receipt.native||r.pc!==receipt.pc||r.pool!==receipt.pool);
  let next:Draft={...draft,pools:[...pools,receipt]};
  if(operation!=='cast')return next;
  if(!isCombatantInAction(actor)||draft.effects?.pending.length)throw Error('Resolve outstanding checks and verify the caster.');
  if(!targets.length||new Set(targets).size!==targets.length||
    targets.some(id=>!draft.entities.some(e=>e.id===id&&isCombatantInAction(e))))
    throw Error('Choose active creatures.');
  const root:OngoingEffect={id:crypto.randomUUID(),name:card.name,source_id:actor.id,
    target_ids:[],owner_id:null,summon_ids:[],concentration:card.concentration,
    rounds_left:card.rounds,instructions:[],notes:card.guidance};
  next=beginEffect(next,root,replace);
  for(const target of targets){
    const id=crypto.randomUUID(),prompt=crypto.randomUUID();
    next=beginEffect(next,{...root,id,target_ids:[target],concentration:false,owner_id:root.id,
      rounds_left:null,stages:{phase:'first',initial:card.initial,final:card.final,ends_on_damage:card.ends_on_damage},
      instructions:[{action:'save',timing:'end',whose:'target',instruction:card.save,amount:'',dc:card.dc,ends_on_success:true}]});
    const state=next.effects!,h=state.history!;
    next=withEffects(next,{...state,history:{...h,decisions:[...h.decisions,
      {id:prompt,effect:id,step:0,at:h.ticks.length-1,actor:target,result:'pending'}]},
      pending:[...state.pending,{id:prompt,effect_id:id,actor_id:target,instruction_index:0,
        instruction:card.save,dc:card.dc,damage:null,amount:''}]});
  }
  return next;
}
