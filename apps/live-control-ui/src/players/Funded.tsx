import {useRef,useState} from "react";
import type {Casting} from "../combat/AttackCast";
import "./funding.css";

type Account={label:string;capacity:number;left:number|null;recover:Record<string,number|"full">};
type Route={sources?:string[];action:string;label:string;key:string;operation:string;turns:number;pool:string|null;ready:boolean;hold?:string|null;
  effect:{kind:string;sides?:number;add?:number;forbid?:string;rounds?:number;route?:{category:string;recall_hours:number}}};
export type Funding={witnesses?:Record<string,string>;token:string;routes:Route[];accounts:Record<string,Account>};
type Decision={choice?:string;occurrence?:string;correct?:string;remaining?:number;face?:number;elapsed?:number;clear?:true};
export type Fund=Decision&{actor:string;cast:string;funding:string};
type Host={refresh?:()=>void;actor:{id:string};casting:Casting};

const words=(s:string)=>s.replaceAll("_"," ");
const balance=(a:Account)=>a.left===null?"unrecorded":a.left+"/"+a.capacity;
function description({effect:e}:Route){
  if(e.kind==="heal")return "Heal 1d"+e.sides+" + "+e.add+" HP, up to maximum.";
  if(e.route)return "Speak with and understand audible "+e.route.category+"s for "+e.rounds+" rounds. Influence applies. Ask about the last "+e.route.recall_hours+" hours.";
  return "Track the effect and end it manually.";
}
export function Funded({view,host}:{view?:Funding|null;host?:Host}){
  if(!view?.routes.length)return null;
  return <Controls key={view.token} view={view} host={host}/>;
}

function Controls({view,host}:{view:Funding;host?:Host}){
  const {accounts,routes}=view;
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
      if(reply.status!=="saved")throw Error("Refresh the sheet to check uses.");
    }catch(e){
      warn(e instanceof Error?e.message:"Check the saved turn.");
      lock.current=false;wait(false);
    }
  }
  return <div className="funded" aria-busy={busy}>
    {[...new Set(routes.map(r=>r.action))].map(id=>{
      const options=routes.filter(r=>r.action===id);
      const first=options[0],die=first.effect.sides;
      const via=[...new Set(options.flatMap(r=>r.sources??[]).map(s=>view.witnesses?.[s]).filter(s=>s&&s!==first.label))];
      return <div key={id}>
        <b>{first.label}</b> · {first.operation==="bonus"?"Bonus action":"Action"}
        {via.length>0&&<small>{via.join(" · ")}</small>}
        <small>{description(first)}</small>
        {options.map(r=>{
          const account=r.pool?accounts[r.pool]:null;
          const choice=options.length===1?"Use":account?.label??"Ritual";
          const cost=account?balance(account):"+"+r.turns+" turns of concentration";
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
    {error&&<small role="alert">{error}{host?.refresh&&<button type="button" onClick={host.refresh}>Refresh</button>}</small>}
  </div>;
}
