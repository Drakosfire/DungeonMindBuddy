import {useRef,useState} from "react";
import type {Casting} from "../combat/AttackCast";
import "./funding.css";
import {CapabilityDialog,explain,type Program,type Damage} from "./CapabilityDialog";
import type {CombatEncounterDraft} from "../combat/combatTypes";

type Account={tier?:number;label:string;capacity:number;left:number|null;recover:Record<string,number|"full">};
export type Route={attack?:number;dc?:number;sources?:string[];action:string;label:string;key:string;operation:string;turns:number;pool:string|null;ready:boolean;hold?:string|null;
  effect:{program?:Program;effects?:{kind:string;amount?:number}[];kind:string;sides?:number;add?:number;forbid?:string;rounds?:number;route?:{category:string;recall_hours:number}}};
export type Funding={links?:{id:string;target:string;choice:string;move:boolean;remaining:number}[];witnesses?:Record<string,string>;token:string;routes:Route[];accounts:Record<string,Account>};
export type Decision={facts?:Record<string,unknown>;choice?:string;occurrence?:string;correct?:string;remaining?:number;face?:number;elapsed?:number;clear?:true};
export type Fund=Decision&{actor:string;cast:string;funding:string};
export type Host={draft?:CombatEncounterDraft;refresh?:()=>void;actor:{id:string};casting:Casting};

const words=(s:string)=>s.replaceAll("_"," ");
const balance=(a:Account)=>a.left===null?"unrecorded":a.left+"/"+a.capacity;
function description({effect:e}:Route){
  if(e.kind==="heal")return "Heal 1d"+e.sides+" + "+e.add+" HP, up to maximum.";
  if(e.route)return "Speak with and understand audible "+e.route.category+"s for "+e.rounds+" rounds. Influence applies. Ask about the last "+e.route.recall_hours+" hours.";
  return "Track the effect and end it manually.";
}
export function Funded({view,host}:{view?:Funding|null;host?:Host}){
  if(!view||(!view.routes.length&&!Object.values(view.accounts).some(a=>a.tier)))return null;
  return <Controls key={view.token} view={view} host={host}/>;
}

function Controls({view,host}:{view:Funding;host?:Host}){
  const {accounts,routes}=view;
  const [open,pick]=useState<{route:Route;origin:HTMLButtonElement;link?:NonNullable<Funding["links"]>[number]}>();
  const [damage,ask]=useState<Damage>();
  const [busy,wait]=useState(false),[error,warn]=useState("");
  const [inputs,set]=useState<Record<string,string>>({});
  const lock=useRef(false),pending=useRef<Fund|undefined>(undefined);
  const entries=Object.entries(accounts);
  const events=[...new Set(entries.flatMap(([,a])=>Object.keys(a.recover)))];
  function number(k:string,label:string,min:number,max:number){
    return <input type="number" aria-label={label} min={min} max={max} required value={inputs[k]??""} disabled={busy}
      onChange={e=>set({...inputs,[k]:e.currentTarget.value})}/>;
  }
  async function send(decision:Decision){
    if(!host||lock.current)return;
    lock.current=true;wait(true);warn("");
    const body={actor:host.actor.id,funding:view.token,...decision};
    const previous=pending.current;
    if(!previous||JSON.stringify({...previous,cast:null})!==JSON.stringify({...body,cast:null}))
      pending.current={...body,cast:crypto.randomUUID()};
    try{
      const reply=await host.casting.send(pending.current!);
      if(reply.status==="ask"&&open){
        ask(reply.decision);lock.current=false;wait(false);return;
      }
      if(reply.status!=="saved")throw Error("Refresh the sheet to check uses.");
    }catch(e){
      warn(e instanceof Error?e.message:"Check the saved turn.");
      lock.current=false;wait(false);
    }
  }
  return <div className="funded" aria-busy={busy}>
    {entries.map(([k,a])=>a.tier&&<div key={k} className="sheet-strike">
      <b>{a.label}</b><span>Level {a.tier} · {balance(a)}</span>
    </div>)}
    {[...new Set(routes.map(r=>r.action))].map(id=>{
      const options=routes.filter(r=>r.action===id);
      const first=options[0],die=first.effect.sides;
      const via=[...new Set(options.flatMap(r=>r.sources??[]).map(s=>view.witnesses?.[s]).filter(s=>s&&s!==first.label))];
      return <div key={id}>
        <b>{first.label}</b> · {first.operation.startsWith("bonus")?"Bonus action":"Action"}
        {via.length>0&&<small>{via.join(" · ")}</small>}
        <small>{explain(first)??description(first)}</small>
        {host&&view.links?.map(link=>{
          const route=options.find(o=>o.key===link.choice);
          return route&&<button type="button" className="item-verb" key={link.id} onClick={e=>pick({route,link,origin:e.currentTarget})}>
            {link.move?"Track or move":"Track"} · {host.draft?.entities.find(a=>a.id===link.target)?.name}
          </button>
        })}
        {options.map(r=>{
          const account=r.pool?accounts[r.pool]:null;
          const choice=options.length===1?"Use":account?.label??"Ritual";
          const cost=account?balance(account):!r.turns?"No charge":"+"+r.turns+" turns of concentration";
          if(r.effect.program||r.effect.effects)return <div key={r.key} className="sheet-strike">
            <span>{account?account.label+" · ":""}{cost}</span>
            {host&&(r.hold?<small>{r.hold}</small>:!r.ready?<small>{account?.left==null?"Set uses below":"Spent"}</small>:
              <button type="button" className="item-verb" disabled={busy} onClick={e=>pick({route:r,origin:e.currentTarget})}>{r.effect.program?"Cast":"Use"}</button>)}
          </div>;
          return <form key={r.key} className="sheet-strike" onSubmit={e=>{
            e.preventDefault();
            void send({choice:r.key,...(die?{face:Number(inputs[r.key])}:{}),...(r.turns?{elapsed:r.turns}:{}),...(r.effect.forbid?{clear:true as const}:{})});
          }}>
            <span>{choice!=="Use"&&choice+" · "}{cost}</span>
            {host&&(r.hold?<small>{r.hold}</small>:r.ready?<label>
              {die&&<>d{die} {number(r.key,first.label+" result",1,die)}</>}
              <button type="submit" className="item-verb" disabled={busy}>
                {r.turns?"Confirm completed ritual":r.effect.forbid?"Use without "+r.effect.forbid.toLowerCase()+" armor":die?"Heal":options.length>1?"Cast":"Use"}
              </button>
            </label>:<small>{account?.left==null?"Set uses below":"Spent"}</small>)}
          </form>;
        })}
      </div>;
    })}
    {host&&entries.length>0&&<details><summary>Uses &amp; recovery</summary>
      {host.refresh&&<div className="sheet-strike"><button type="button" className="item-verb" disabled={busy} onClick={host.refresh}>Refresh uses</button></div>}
      {entries.map(([k,a])=><form className="sheet-strike" key={k} onSubmit={e=>{e.preventDefault();void send({correct:k,remaining:Number(inputs[k])})}}>
        <span>{a.label}</span>
        {a.left===null&&<button type="button" disabled={busy} className="item-verb" onClick={()=>void send({correct:k,remaining:a.capacity})}>Start full</button>}
        <label>{number(k,a.label+" remaining",0,a.capacity)} / {a.capacity}
          <button className="item-verb" type="submit" disabled={busy}>Set</button>
        </label>
      </form>)}
      <small>Record a completed rest for this character. Turn actions stay unchanged.</small>
      <div className="sheet-strike">{events.map(ev=>{
        const unknown=entries.some(([,a])=>a.left===null&&typeof a.recover[ev]==="number");
        return <button key={ev} className="item-verb" type="button" disabled={busy||unknown} onClick={()=>void send({occurrence:ev})}>
          {words(ev)}{unknown?" · set uses first":""}
        </button>;
      })}</div>
    </details>}
    {open&&host&&<CapabilityDialog {...open} host={host} view={view} send={send} busy={busy} damage={damage} error={error} close={()=>{pick(undefined);ask(undefined);warn("")}}/>}
    {!open&&error&&<small role="alert">{error}{host?.refresh&&<button type="button" onClick={host.refresh}>Refresh</button>}</small>}
  </div>;
}
