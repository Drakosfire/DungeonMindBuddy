import {useState} from "react";
import type {Casting} from "../combat/AttackCast";

type Pool="action"|"bonus"|"response";
type Balance={key:Pool;label:string;left:number};
export type Ruling={cast:string;actor:string;adjust:Pool;spend:boolean;reason:string};
export type Allowances={
  active:boolean;replay:boolean;hold:string|null;magic:string|null;paid:string|null;
  attacks:number;locked:string[];balances:Balance[];
  rulings:{label:string;text:string;spent:boolean}[];
};

export function AllowanceBar({value,casting,actor}:{value:Allowances;casting:Casting;actor:string}){
  const [selection,select]=useState<Pool>();
  const [reason,explain]=useState("");
  const [busy,wait]=useState(false);
  const [error,warn]=useState("");
  const pool=value.balances.find(b=>b.key===selection);
  function choose(key?:Pool){
    select(selection===key?undefined:key);
    explain("");warn("");
  }
  async function record(b:Balance){
    if(!reason.trim()||busy)return;
    wait(true);
    try{
      const result=await casting.send({actor,adjust:b.key,spend:b.left>0,reason:reason.trim(),cast:crypto.randomUUID()});
      if(result.status!=="saved")throw Error("Refresh the sheet before adjusting this turn.");
      choose();
    }catch(err){warn(err instanceof Error?err.message:"Reopen the encounter to check the ruling.");}
    finally{wait(false);}
  }
  return <div className="turn-balances" role="group" aria-label="Turn allowances">
    {value.balances.map(b=>{
      const off=!value.active&&b.key!=="response";
      const label=b.key==="bonus"?"Bonus":b.label;
      const state=off?"—":!b.left?"spent":value.hold?"held":"ready";
      const verb=b.left?"Record":"Restore";
      return <button key={b.key} type="button" disabled={busy||off||value.replay}
        title={off?"Available on their turn":verb+" "+b.label+" · GM ruling"}
        aria-expanded={pool?.key===b.key} data-state={state}
        onClick={()=>choose(b.key)}>{label} <strong>{state}</strong></button>;
    })}
    {value.hold&&<small role="status">{value.hold}</small>}
    {pool&&<form onSubmit={e=>{e.preventDefault();void record(pool);}} onKeyDown={e=>{
      if(e.key==="Escape"){e.stopPropagation();choose();}
    }}>
      <label>GM ruling · {pool.label}
        <input autoFocus placeholder="Ability or reason" maxLength={160} required value={reason}
          disabled={busy} onChange={e=>explain(e.target.value)}/>
      </label>
      <button disabled={busy||!reason.trim()} type="submit">{pool.left?"Record use":"Restore"}</button>
      <button type="button" disabled={busy} onClick={()=>choose()} aria-label="Cancel ruling">×</button>
      <small>Changes this allowance only. HP, slots and items stay as recorded.</small>
      {value.rulings.map((r,i)=><small key={i}>{r.label} {r.spent?"used":"restored"} · {r.text}</small>)}
      {error&&<small role="alert">{error}</small>}
    </form>}
  </div>;
}
