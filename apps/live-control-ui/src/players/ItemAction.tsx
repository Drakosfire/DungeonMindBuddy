import {createContext,useContext,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {Casting} from '../combat/AttackCast';
import type {CombatEntity,CombatEncounterDraft} from '../combat/combatTypes';
import {TrackerTargets} from '../combat/TrackerTargets';
import type {View,Entry} from './Inventory';
import type {Definition} from './ItemBinding';

type Host={actor:CombatEntity;draft:CombatEncounterDraft;casting?:Casting};
export const ItemHost=createContext<Host|null>(null);
export type ItemAttempt={opening?:number;wake?:string;item:string;stock_pin:string;actor:string;target:string;cast:string;ammunition?:string;
  mode:string;hands:number;feet:number;roll:string;defense:string;answers:{request:string;value:number[]}[]};
type Ask={request:string;decision:{kind:string;flat?:number;critical?:boolean;pools:{dice:number;sides:number}[]}};
function binding(item:Entry){
  if(item.recognition&&item.quantity!==0)return item.recognition.binding;
  if(item.available&&!item.stale&&!item.uncertain&&item.state==="carried"&&item.quantity){
    const last=item.reviews.at(-1);
    if(last?.observation.binding?.ready)return last.observation.binding;
  }
}
export function ItemAction({item,view}:{item:Entry;view:View}){
  const host=useContext(ItemHost);
  const [mode,useMode]=useState('');
  const b=binding(item);
  const d=b&&view.definitions?.[b.definition];
  if(!d||!b||!['attack','restore'].includes(d.kind))return null;
  const ammo=d.ammo?view.items.filter(row=>binding(row)?.definition==='ammo/'+b.definition||
    (row.quantity!==0&&row.recognition?.for_weapons?.includes(b.definition))):[];
  const summary=d.ammo&&ammo.length>0&&<small>{ammo.length===1
    ?ammo[0].name+(ammo[0].quantity==null?" · count needed":" · "+ammo[0].quantity+" left")
    :ammo.length+" compatible stacks"}</small>;
  if(!host?.casting||!view.stock_pin)return <>{summary}</>;
  if(d.ammo&&!ammo.length)return <small>Check {d.ammo.toLowerCase()} stock in Players.</small>;
  if(host.actor.id!==host.draft.active_turn_entity_id)return <>
    {summary}
    {item.recognition&&<button type="button" className="spell-cast" disabled>Attack</button>}
    <small>Available on {host.actor.name}’s turn</small>
  </>;
  return <>
    {summary}
    {d.kind==="attack"?d.modes?.map(m=><button type="button" className="spell-cast" key={m} onClick={()=>useMode(m)}>{m==='thrown'?'Throw':'Attack'}</button>):
      ["Drink","Administer"].map(label=><button type="button" className="spell-cast" key={label} onClick={()=>useMode(label.toLowerCase())}>{label}</button>)}
    {mode&&<Wizard {...host} casting={host.casting} mode={mode} item={item} rule={d} pin={view.stock_pin} ammo={ammo} cancel={()=>useMode('')}/>}
  </>;
}

function Wizard({casting,draft,actor,item,rule,pin,mode,cancel,ammo}:Host&{casting:Casting;mode:string;item:Entry;pin:string;rule:Definition;cancel:()=>void;ammo:Entry[]}){
  const tracker=useContext(TrackerTargets);
  const self=mode==="drink";
  const [stack,selectStack]=useState("");
  const paid=mode==="thrown"?item:ammo.length===1?ammo[0]:ammo.find(a=>a.key===stack);
  const [target,pick]=useState(self?actor.id:"");
  const [ask,question]=useState<Ask>();
  const [request,remember]=useState<ItemAttempt>();
  const [busy,wait]=useState(false),[error,warn]=useState("");
  const lock=useRef(false);
  const dialog=useRef<HTMLDialogElement>(null);
  const selected=draft.entities.find(row=>row.id===target);
  const eligible=draft.entities.filter(e=>!e.waiting_to_enter&&!e.defeated&&e.id!==actor.id&&(rule.kind!=="attack"||Number(e.hp)>0));
  const dock=!self&&!ask?tracker?.host.current:null;
  const publish=tracker?.set;
  useLayoutEffect(()=>{
    if(dock&&publish){
      publish({eligible:eligible.map(e=>e.id),limit:1,targets:target?[target]:[],choose:(id,add)=>{if(!lock.current){warn("");pick(add?id:"")}},cancel,busy});
      return ()=>publish(null);
    }
    const node=dialog.current!;
    if(tracker?.sheet.current&&!tracker.sheet.current.open)tracker.sheet.current.showModal();
    node.showModal();
    return ()=>node.close();
  },[dock,publish,target,busy]);
  async function run(body:ItemAttempt){
    if(lock.current)return;
    lock.current=true;wait(true);warn("");remember(body);
    try{
      const reply=await casting.send(body);
      if(reply.status==="saved"){cancel();return}
      if(reply.status!=="ask")throw Error("Review availability and target.");
      question(reply as unknown as Ask);
    }catch(e){warn(e instanceof Error?e.message:"Reopen the encounter to check the result.")}
    finally{lock.current=false;wait(false)}
  }
  const content=<>
    <header><strong>{item.name} · {selected?.name||"Choose a target"}</strong>
      <button type="button" aria-label="Cancel item action" disabled={busy} onClick={cancel}>×</button>
    </header>
    {error&&<div role="alert">{error} {ask&&request&&<button disabled={busy} onClick={()=>void run(request)}>Retry</button>}</div>}
    <fieldset disabled={busy} onChange={()=>warn("")}>
    {ask&&request?<form key={ask.request} onSubmit={e=>{
      e.preventDefault();
      const value=new FormData(e.currentTarget).getAll("face").map(Number);
      void run({...request,answers:[...request.answers.slice(0,request.answers.findIndex(a=>a.request===ask.request)<0?request.answers.length:-1),{request:ask.request,value}]});
    }}>
      <b>{ask.decision.critical?"Critical hit · ":""}{ask.decision.kind} {ask.decision.flat?"+ "+ask.decision.flat:""}</b>
      <div>{ask.decision.pools.flatMap((pool,k)=>Array.from({length:pool.dice},(_,i)=>
        <label key={k+"-"+i}>d{pool.sides} <input autoFocus={!k&&!i} name="face" type="number" required min={1} max={pool.sides}/></label>))}</div>
      <button type="submit" className="primary">Resolve →</button>
    </form>:<form onSubmit={e=>{
      e.preventDefault();if(!target)return;
      const f=new FormData(e.currentTarget);
      void run({wake:f.has("wake")?target:undefined,actor:actor.id,cast:crypto.randomUUID(),target,mode,item:item.key,stock_pin:pin,answers:[],
        opening:f.has("opening")?Number(f.get("opening")):undefined,
        ammunition:ammo.length===1?ammo[0].key:f.get('ammo')?.toString(),hands:Number(f.get('hands')??0),feet:Number(f.get('feet')??0),
        defense:String(f.get('defense')??'normal'),roll:String(f.get('roll')??'normal')});
    }}>
      {!self&&!dock&&eligible.map(row=><button key={row.id} type="button" aria-pressed={row.id===target} onClick={()=>pick(row.id)}>{row.name}</button>)}
      {!self&&<label>Distance (ft) <input type="number" name="feet" min="0" required max={rule.feet}/></label>}
      {rule.kind==="attack"&&<>
        <label>Hands available <select name="hands" required defaultValue="">
          <option value="">Choose…</option>{rule.grip===1&&!rule.ammo&&<option>1</option>}<option>2</option></select></label>
        {ammo.length>1&&<label>Ammunition<select name="ammo" required value={stack} onChange={e=>selectStack(e.target.value)}><option value="">Choose…</option>
          {ammo.map((v,i)=><option key={v.key} value={v.key}>{i+1} · {v.name}{v.quantity!=null?" × "+v.quantity:""}</option>)}</select></label>}
        {paid&&(paid.quantity==null
          ?<label key={paid.key}>How many {paid.name} before this attack?<input type="number" name="opening" min="1" max={2147483647} required/></label>
          :<small>Spend 1 · {paid.name} · {paid.quantity} left before attack</small>)}
        <details><summary>Roll and {rule.damage} defense</summary>
          <label>Attack <select name="roll"><option>normal</option><option>advantage</option><option>disadvantage</option></select></label>
          <label>Defense <select name="defense"><option>normal</option><option>resistance</option><option>immunity</option><option>vulnerability</option></select></label>
        </details>
      </>}
      {selected?.hp===0&&<label key={target}><input name="wake" type="checkbox" required/> Alive and unconscious only from zero HP</label>}
      <button type="submit" className="primary" disabled={!target}>{mode==="administer"?"Administer":self?"Drink":"Attack"} →</button>
    </form>}
    </fieldset>
  </>;
  if(dock)return createPortal(<section aria-label={"Target for "+item.name} className="combat-effects attack-wizard tracker-cast">{content}</section>,dock);
  return createPortal(<dialog aria-label={"Use "+item.name} className="combat-effects attack-wizard" ref={dialog}
    onCancel={e=>{e.preventDefault();if(!busy)cancel()}}>{content}</dialog>,document.body);
}
