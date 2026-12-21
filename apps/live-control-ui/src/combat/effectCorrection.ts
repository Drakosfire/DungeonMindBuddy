import type {AnyCombatDraft} from './ManualCombatTypes';
import type {OngoingEffect,DecisionRecord,EffectPrompt} from './ongoingEffects';
import {beginEffect,endEffect,releaseRecipient,withEffects} from './effectResolution';
import {match} from './mechanicalHistory';

export type Missed = {key:string; at:number; actor:string; step:number; current:boolean};
export type Outcome = 'success'|'failure'|'skipped'|'assumed'|'pending';

export function preview(draft:AnyCombatDraft,item:OngoingEffect,began:number|null) {
  const h=draft.effects?.history;
  const rows:Missed[]=[];
  let remaining=item.rounds_left;
  let expired=false;
  let expiration=-1;
  if (!h || began===null || began<0) return {rows,remaining,expired,expiration};
  let current=h.ticks.length;
  const actor=draft.schema==='dmb_combat_encounter_draft_v1'?draft.active_turn_entity_id:draft.turn.active_actor_id;
  for(let at=h.ticks.length-1;at>=0;at--) {
    if(h.ticks[at].kind==='turn.start'){
      if(h.ticks[at].actor===actor) current=at;
      break;
    }
  }
  for(let at=began;at<h.ticks.length;at++){
    if(rows.length>500)break;
    const t=h.ticks[at];
    if(t.kind==='effect.applied'||t.kind==='effect.ended')continue;
    item.instructions.forEach((_,step)=>{
      for(const key of match(h,at,item,step,began)){
        if(rows.length<=500)rows.push({key:JSON.stringify(key),at,actor:key[4],step,current:at>=current});
      }
    });
    if(t.kind==='round.end' && remaining!==null && --remaining===0){expired=true;expiration=at;break;}
  }
  return {rows,remaining,expired,expiration};
}

// Share the cutoff calculation between the editor and committed history.
export function reviewRows(rows:Missed[],item:OngoingEffect,answers:Record<string,Outcome>) {
  const released=new Map<string,number>();
  const relevant:Missed[]=[];
  for(const row of rows){
    if(released.has(row.actor))continue;
    relevant.push(row);
    if(row.current||answers[row.key]!=='success')continue;
    const scope=item.instructions[row.step].ends_on_success;
    if(!scope)continue;
    if(scope===true||released.size+1===item.target_ids.length)
      return {relevant,released,ended:true};
    released.set(row.actor,row.at);
  }
  return {relevant,released,ended:false};
}

export function applyTimed(draft:AnyCombatDraft,item:OngoingEffect,replace:string|undefined,
    began:number|null,now:boolean,answers:Record<string,Outcome>,assume:boolean) {
  const h=draft.effects?.history;
  if(began!==null && (h?.ticks[began]?.kind!=='turn.start' || draft.effects!.cursor<draft.effects!.processed))
    throw new Error('Return to the current turn and choose a recorded start.');
  if(began!==null && (item.owner_id||item.concentration||item.summon_ids.length))
    throw new Error('Record linked effects and concentration now. Review earlier links separately.');
  if(began!==null && h){
    const boundary=[...h.ticks].reverse().find(t=>t.kind==='turn.start'||t.kind==='round.end');
    if(boundary?.kind==='round.end' && boundary.number!==null)throw new Error('Finish closing this round before backdating.');
  }
  const {rows,remaining,expired,expiration}=preview(draft,item,began);
  if(rows.length>500)throw new Error('Choose a more recent turn or fewer targets.');
  const started=beginEffect(draft,{...item,rounds_left:remaining||null},replace);
  const state=started.effects!;
  const history=state.history!;
  const span=history.intervals[history.intervals.length-1];
  if(began!==null) span.began=began;
  if(now && began===null) item.instructions.forEach((_,step)=>{
    for(const actor of item.target_ids)rows.push({key:'',at:span.applied,actor,step,current:true});
  });
  const pending:EffectPrompt[]=[];
  const records:DecisionRecord[]=[];
  const {relevant,released,ended}=reviewRows(rows,item,assume?{}:answers);
  for(const row of relevant){
    const instruction=item.instructions[row.step];
    const result:Outcome=row.current?'pending':assume?'assumed':answers[row.key];
    if(!result || (!row.current && result==='pending'))throw new Error('Review the missed checks or assume still active.');
    const id=crypto.randomUUID();
    records.push({id,effect:item.id,actor:row.actor,step:row.step,at:row.at,result});
    if(result==='pending')pending.push({id,effect_id:item.id,actor_id:row.actor,instruction_index:row.step,
      instruction:instruction.instruction,dc:instruction.dc,amount:instruction.amount,damage:null});
  }
  if(expired && pending.length)throw new Error('Resolve the open round before correcting this duration.');
  let next=withEffects(started,{...state,history:{...history,decisions:[...history.decisions,...records]},
    pending:[...state.pending,...pending]});
  for(const [actor,at] of released) next=releaseRecipient(next,item.id,actor,at);
  if(!ended&&!expired)return next;
  const closed=endEffect(next,item.id);
  const final=closed.effects!;
  const stop=ended?records[records.length-1].at:expiration;
  return withEffects(closed,{...final,history:{...final.history!,intervals:final.history!.intervals.map(i=>
    i.effect===item.id?{...i,stop_after:stop}:i)}});

}
