import type {Segment} from "./graphPaths";
export type Change =
  | {kind:"label"; id:string; title:string; activity:string}
  | {kind:"split"; id:string; before:string}
  | {kind:"join"; id:string; next:string};
export type Section=Segment & {title?:string};
export const choices=["scene","combat","confrontation","negotiation","exchange","crafting","exploration","conversation","travel","planning","recovery"];

function divided(g:Section,ids:string[],side:string):Section {
  const members=new Set(ids);
  return {...g,id:g.id+"/"+side+"/"+ids.length,members:ids,reason:"GM split",
    actions:g.actions.filter(k=>members.has(k)),highlights:g.highlights.filter(k=>members.has(k))};
}

export function revise(input:Section[],change:Change):Section[]|null {
  if(!change || typeof change.id!=="string") return null;
  const i=input.findIndex(g=>g.id===change.id);
  if(i<0)return null;
  const out=input.slice(),g=input[i];
  if(change.kind==="split"){
    const j=g.members.indexOf(change.before);
    if(j<=0)return null;
    out.splice(i,1,divided(g,g.members.slice(0,j),"L"),divided(g,g.members.slice(j),"R"));
  }else if(change.kind==="join"){
    const next=input[i+1];
    if(!next||next.id!==change.next)return null;
    out.splice(i,2,{...g,id:g.id+"+"+next.id,reason:"GM merge",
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
