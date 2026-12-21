import {useState} from "react";
import {ReadingView,type ReferenceView} from "../../players/Reading";
import type {StatblockViewModel} from "./statblockViewModel";

export function creatureReference(view:StatblockViewModel):ReferenceView {
  const spans:ReferenceView["evidence"]["spans"]=[];
  const {entries,links,unresolved}:ReferenceView["interpretation"]={entries:[],links:[],unresolved:[]};
  const groups=new Map<string,string[]>();
  function add(id:string,key:string,label:string,section:string,role:string,text:string){
    spans.push({id,text,citation:"Revision "+view.candidateId+" · "+role+" · "+key});
    entries.push({id,label,roles:[role],refs:[id],facts:[]});
    const rows=groups.get(section)??[];
    rows.push(id);
    groups.set(section,rows);
  }
  for(const rule of view.ruleElements){
    const id="rule/"+rule.key;
    const activation=rule.activation;
    add(id,rule.key,rule.name,rule.section.replace(/_/g," "),"capability",[
      activation.kind,activation.trigger,activation.timingText,rule.usage.summary,
      rule.rulesText||rule.summary,...rule.mechanicDetails.lines,
      ...rule.mechanicDetails.spellGroups?.map(group=>group.label+": "+group.spells.map(spell=>spell.name).join(", "))??[],
    ].filter(Boolean).join("\n"));
    const resource=rule.usage.resourceKey;
    if(resource&&!rule.costs.some(cost=>cost.resourceKey===resource)){
      if(view.resources.some(pool=>pool.key===resource)){
        links.push({id:id+"/usage",kind:"uses",from:id,to:"pool/"+resource,facts:[]});
      }else unresolved.push({reason:"Unresolved resource · "+resource,refs:[id],candidates:[id]});
    }
    rule.costs.forEach((cost,i)=>{
      if(!view.resources.some(r=>r.key===cost.resourceKey)){
        unresolved.push({reason:"Unresolved cost · "+cost.amount+" × "+cost.resourceKey,refs:[id],candidates:[id]});
        return;
      }
      links.push({id:id+"/"+i,kind:"spends",from:id,to:"pool/"+cost.resourceKey,
        facts:[{key:"amount",value:cost.amount,state:"known",printed:""}]});
    });
  }
  for(const pool of view.resources){
    add("pool/"+pool.key,pool.key,pool.name,"Resources","resource",
      ["Maximum "+pool.maximum,"Refresh "+pool.refresh,pool.rulesText].filter(Boolean).join("\n"));
  }
  return {evidence:{spans},interpretation:{entries,links,unresolved},
    view:{groups:Array.from(groups,([label,entries],i)=>({id:String(i),label,entries,layout:"rows"}))}};
}

export function CreatureReference({view}:{view:StatblockViewModel}){
  const [open,set]=useState(false);
  if(view.recordKind!=="revision"||!view.ruleElements.length)return null;
  return <details onToggle={event=>set(event.currentTarget.open)}>
    <summary>Abilities &amp; linked resources</summary>
    {open&&<><p>Revision limits only. Remaining uses are unknown.</p>
      <ReadingView reading={creatureReference(view)} exceptions={[]}/></>}
  </details>;
}
