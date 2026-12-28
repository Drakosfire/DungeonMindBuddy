import {useState, type FormEvent} from "react";
import {api, message, type Catalog,type Snapshot} from "./api";
import "./inventory.css";

type Props={historical?:boolean;world:string;record:Snapshot;catalog:Pick<Catalog,"native_world_id"|"binding_version">};
interface Finding {
  session:number; note:string; quantity:number|null; place:string; state:string;
  light:null|{feet:number;additional_dim?:number;band:string;exposure:string;magical:boolean|null};
}
interface Entry {
  key:string;name:string;source:string;state:string;place:string;quantity:number|null;
  stale:boolean;available:boolean;
  history:{session:number|null;relation:string;from_name:string;to_name:string;refs:string[];identity_refs?:string[];assertion:string;confirmed:boolean;campaign:string}[];
  reviews:{version:number;observation:Finding}[];
}
type View={items:Entry[];campaign:string;campaigns:string[];expected:number;graph_revision:string;can_review:boolean};
const statuses=["carried","stored","consumed","transferred","unknown"];

function Editor({row,save,cancel,busy}:{row?:Entry;save:(form:FormData)=>void;cancel:()=>void;busy:boolean}){
  const previous=row?.reviews.at(-1)?.observation;
  const old=row?.stale?undefined:previous;
  const last=Math.max(previous?.session??0,...(row?.history.map(h=>h.session??0)??[]));
  const light=old?.light;
  const [band,setBand]=useState(light?.band??"unknown");
  function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    save(new FormData(e.currentTarget));
  }
  return <form onSubmit={submit} aria-label="Record item"><fieldset disabled={busy}>
    <legend>{row?"Review "+row.name:"Record an item"}</legend>
    {!row&&<label className="full">Item name<input name="name" required maxLength={256}/></label>}
    <label>Session<input name="session" type="number" required min={last||1} max={2147483647} defaultValue={last||""}/></label>
    <label>State<select name="state" defaultValue={old?.state??(statuses.includes(row?.state??"")?row?.state:"unknown")}>
      {statuses.map(s=><option key={s}>{s}</option>)}</select></label>
    <label>Count<input name="quantity" type="number" min="0" max={2147483647} defaultValue={old?.quantity??""} placeholder="Unknown"/></label>
    <label>Where or with whom<input name="place" maxLength={256} defaultValue={old?.place??row?.place}/></label>
    <label className="full">Evidence or GM ruling<textarea name="note" rows={2} required maxLength={1000}/></label>
    <details className="full" open={!!light}><summary>Light source</summary>
      <div className="inv-grid">
      <label>Radius in feet<input type="number" name="feet" min="1" max="100000" defaultValue={light?.feet} placeholder="None"/></label>
      <label>Intensity<select name="band" value={band} onChange={e=>setBand(e.target.value)}><option>unknown</option><option>bright</option><option>dim</option></select></label>
      {band==="bright"&&<label>Extra dim light (ft)<input type="number" name="additional_dim" min="0" max="100000" defaultValue={light?.additional_dim} placeholder="None"/></label>}
      <label>Exposure<select name="exposure" defaultValue={light?.exposure}><option>unknown</option><option>covered</option><option>exposed</option></select></label>
      <label>Origin<select name="magic" defaultValue={light?.magical==null?"unknown":light.magical?"magical":"ordinary"}><option>unknown</option><option>magical</option><option>ordinary</option></select></label>
      </div><small>Leave radius blank to remove light. Unknown properties stay descriptive.</small>
    </details>
    <div className="full inv-tools"><button type="button" onClick={cancel}>Cancel</button><button className="inv-save">Save observation</button></div>
  </fieldset></form>;
}

export function Inventory(props:Props){
  const {world,catalog,record}=props;
  if(props.historical)return <details className="pc-inventory">
    <summary>Inventory</summary>
    <small>Sheet v{record.revision} · Read only. Open the current sheet in Players to review World items.</small>
    <div className="pc-lines">{record.sheet.inventory||"No sheet items recorded"}</div>
    <div>Sheet gold · {record.sheet.gold??"—"} gp</div>
  </details>;
  const key=JSON.stringify([world,catalog.native_world_id,catalog.binding_version,record.pc_id,record.revision,record.operation_id]);
  return <BoundInventory key={key} {...props}/>;
}

function BoundInventory({world,record,catalog}:Props){
  const [scope,select]=useState<string>();
  const [view,show]=useState<View>();
  const [busy,wait]=useState(false),[error,warn]=useState(""),[notice,announce]=useState("");
  const [editing,edit]=useState<Entry|"new">(),[through,at]=useState("");
  const identity={pc_id:record.pc_id,revision:record.revision,native_world_id:catalog.native_world_id,binding_version:catalog.binding_version};
  async function load(campaign?:string,time="",write?:object){
    wait(true);warn("");announce("");
    try{
      if(write){
        await api(world,"/inventory",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...identity,...write})});
        edit(undefined);announce("Observation saved.");
      }
      show(undefined);select(campaign);at(time);
      const q=new URLSearchParams(Object.entries(identity).map(([k,v])=>[k,String(v)]));
      if(campaign!==undefined)q.set("campaign",campaign);
      if(time)q.set("through",time);
      const response=await api(world,"/inventory?"+q);
      const result:View=await response.json();show(result);select(result.campaign);
    }catch(err){warn(message(err));}
    finally{wait(false);}
  }
  function save(form:FormData){
    if(!view||!editing||busy)return;
    const value=(key:string)=>String(form.get(key)??"").trim();
    const state=value("state"),count=value("quantity"),magic=value("magic");
    if(count && (["transferred","consumed"].includes(state)?Number(count)>0:["stored","carried"].includes(state)&&Number(count)===0)){
      warn("Count the units still held. Use zero or leave blank if none remain.");return;
    }
    void load(view.campaign,"",{campaign:view.campaign,graph_revision:view.graph_revision,expected:view.expected,
      operation_id:crypto.randomUUID(),...(editing==="new"?{name:value("name")}:{key:editing.key}),
      observation:{session:Number(value("session")),state,place:value("place"),quantity:count?Number(count):null,note:value("note"),
        light:value("feet")?{feet:Number(value("feet")),band:value("band"),...(value("additional_dim")?{additional_dim:Number(value("additional_dim"))}:{}),exposure:value("exposure"),magical:magic==="unknown"?null:magic==="magical"}:null}});
  }
  const editor=<Editor row={editing==="new"?undefined:editing} busy={busy} cancel={()=>{edit(undefined);warn("");}} save={save}/>;
  return <details className="pc-inventory" onToggle={e=>{
    if(e.target===e.currentTarget&&e.currentTarget.open&&!view&&!busy)void load(scope,through);
  }}><summary>Inventory</summary>
    <div className="inv-tools"><span>Sheet gold · {record.sheet.gold??"—"} gp</span>
      <button disabled={busy||!!editing} onClick={()=>load(scope,through)}>{view?"Refresh":"Load World"}</button>
      {!view&&!busy&&error&&(scope||through)&&<button onClick={()=>load("")}>Show World only</button>}
      {view?.can_review&&<button disabled={busy||!!editing} onClick={()=>edit("new")}>+ Item</button>}
    </div>
    {busy&&<p role="status">Checking inventory…</p>}
    {notice&&<p role="status">{notice}</p>}
    {error&&<p role="alert">{error}</p>}
    {view&&<>
      <form className="inv-tools" key={view.campaign+":"+through} onSubmit={e=>{
        e.preventDefault();const data=new FormData(e.currentTarget);void load(view.campaign,String(data.get("time")??""));
      }}>
        {view.campaigns.length>0&&<select aria-label="Campaign" disabled={!!editing||busy} value={view.campaign} onChange={e=>load(e.target.value,through)}>
          <option value="">World only</option>{view.campaigns.map(c=><option key={c}>{c}</option>)}</select>}
        <input aria-label="Through session" placeholder="Session" name="time" disabled={!!editing||busy} type="number" min="1" defaultValue={through}/>
        <button disabled={!!editing||busy}>Show</button>
        {through&&<button disabled={busy} type="button" onClick={()=>load(view.campaign)}>Latest</button>}
      </form>
      <small>{through?"Through session "+through+" · Read only":"Last reported · Counts shown only if known."}</small>
      {!through&&!view.can_review&&<p>Link this character to the selected World or campaign before reviewing items.</p>}
      {editing==="new"&&editor}
      {!view.items.length&&<p>No items recorded in this scope.</p>}
      {view.items.map(item=><details key={item.key}>
        <summary>{item.quantity!=null&&<b>{item.quantity} × </b>}{item.name} <small> · {item.stale?"Needs review":item.state==="unknown"&&item.source==="sheet"?"Sheet":item.state}{item.place&&" · "+item.place}</small></summary>
        <details><summary>Source references</summary><small>{item.key}</small>{item.history.map(h=><div key={h.assertion}><small>{[h.campaign,h.assertion,...h.refs,...(h.identity_refs??[])].filter(Boolean).join(" · ")}</small></div>)}</details>
        {item.history.map(h=><div key={h.assertion} className="inv-proof">
          {h.session?"S"+h.session:"Undated"} · {h.from_name} {h.relation} {h.to_name}{!h.confirmed&&" (unconfirmed)"}
          </div>)}
        {item.reviews.map(({version,observation:o})=><div className="inv-proof" key={version}>
          GM · S{o.session} · {o.state} {o.quantity??""} {o.place} — {o.note}
          {o.light&&<small>{o.light.feet} ft · {o.light.band}{o.light.additional_dim?" + "+o.light.additional_dim+" ft dim":""} · {o.light.exposure} · {o.light.magical==null?"origin unknown":o.light.magical?"magical":"ordinary"}</small>}</div>)}
        {item.stale&&<p>Evidence changed. Earlier rulings remain in history.</p>}
        {item.available&&view.can_review&&(editing===item?editor:<button disabled={busy||!!editing} onClick={()=>edit(item)}>Update item</button>)}
      </details>)}
    </>}
    {!view&&(record.sheet.level!==null||error)&&<div className="pc-lines">{record.sheet.inventory||"No sheet items recorded"}</div>}
  </details>;
}
