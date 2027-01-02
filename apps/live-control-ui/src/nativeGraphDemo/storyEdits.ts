import type {Segment} from "./graphPaths";
export type Change = {anchor?:string;offset?:number;neighbor?:string} & (
  | {kind:"label"; id:string; title:string; activity:string}
  | {kind:"split"; id:string; before:string}
  | {kind:"join"; id:string; next:string});
export type Section=Segment & {title?:string};
export const choices=["scene","combat","confrontation","negotiation","exchange","crafting","exploration","conversation","travel","planning","recovery"];

function divided(g:Section,ids:string[],side:string):Section {
  const members=new Set(ids);
  return {...g,editKey:g.editKey && side+"("+ids.length+","+g.editKey+")",id:g.id+"/"+side+"/"+ids.length,members:ids,reason:"GM split",
    actions:g.actions.filter(k=>members.has(k)),highlights:g.highlights.filter(k=>members.has(k))};
}

// Store the original operation too, so older clients can still replay by ID.
export function anchor(input:Section[],change:Change):Change {
  const i=input.findIndex(g=>g.id===change.id);
  const g=input[i];
  if(!g?.editKey)return change;
  if(change.kind==="join"){
    const next=input[i+1];
    if(!next?.editKey||next.id!==change.next)return change;
    return {...change,anchor:g.editKey,neighbor:next.editKey};
  }
  if(change.kind==="split")return {...change,anchor:g.editKey,offset:g.members.indexOf(change.before)};
  return {...change,anchor:g.editKey};
}

export function revise(input:Section[],change:Change):Section[]|null {
  if(!change || typeof change.id!=="string") return null;
  const anchored=change.anchor!==undefined;
  if(anchored && (typeof change.anchor!=="string"||!change.anchor))return null;
  const matches=(g:Section)=>anchored?g.editKey===change.anchor:g.id===change.id;
  const i=input.findIndex(matches);
  if(i<0||input.findIndex((g,j)=>j>i&&matches(g))!==-1)return null;
  const out=input.slice(),g=input[i];
  if(change.kind==="split"){
    const j=anchored?change.offset??-1:g.members.indexOf(change.before);
    if(!Number.isSafeInteger(j)||j<=0||j>=g.members.length)return null;
    out.splice(i,1,divided(g,g.members.slice(0,j),"L"),divided(g,g.members.slice(j),"R"));
  }else if(change.kind==="join"){
    const next=input[i+1];
    if(!next)return null;
    if(anchored ? !change.neighbor||next.editKey!==change.neighbor||input.filter(x=>x.editKey===change.neighbor).length!==1 : next.id!==change.next)return null;
    out.splice(i,2,{...g,editKey:g.editKey && next.editKey ? "J("+g.editKey+","+next.editKey+")" : undefined,id:g.id+"+"+next.id,reason:"GM merge",
      members:[...g.members,...next.members],activities:[...new Set([...g.activities,...next.activities])],
      actions:[...g.actions,...next.actions],highlights:[...g.highlights,...next.highlights]});
  }else if(change.kind==="label" && typeof change.title==="string" && change.title.length<=120 && choices.includes(change.activity)){
    out[i]={...g,title:change.title.trim(),activity:change.activity,reason:"GM label"};
  }else return null;
  return out;
}

export function replay(input:Segment[],changes:Change[]){
  let sections:Section[]=input, held=0;
  for(const change of changes){
    const updated=revise(sections,change);
    if(updated)sections=updated;
    else held++;
  }
  return {sections,held};
}

// Migrate only operations that still replay exactly against the current IDs.
export function protect(input:Segment[],changes:Change[]){
  let current:Section[]=input;
  return changes.map(change=>{
    const next=revise(current,change);
    if(!next)return change;
    const candidate=change.anchor===undefined?anchor(current,change):change;
    const safe=candidate===change||revise(current,candidate);
    current=next;
    return safe?candidate:change;
  });
}
