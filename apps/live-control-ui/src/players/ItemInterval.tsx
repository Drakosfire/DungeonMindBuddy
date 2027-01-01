import {useState} from "react";
import {message} from "./api";
import type {Capacity,Selection} from "./ActiveItems";

export type Check={
  intent:"begin"|"observe"|"release";
  dead?:boolean; no_replacement?:true; blocked?:boolean;
  separation?:{min_feet:number;continuous_minutes:number};
  rest?:{
    minutes?:number; start_points?:number; qualifying_activity?:boolean;
    interruptions?:string[]; contact?:boolean; used_for_inspection?:boolean;
  };
};
type Props={save?:(request:Selection)=>void; selection:Selection; attuned:boolean; compare:(request:Selection)=>Promise<Capacity>};

function explain(reply:Capacity){
  if(reply.decision==="unverified")return "Verify the saved class and level in Players.";
  const result=reply.check;
  if(!result)return "Couldn’t verify this check. Refresh the sheet.";
  const {outcome,reason}=result;
  if(outcome==="begin")return "This rest qualifies for attunement. No change saved.";
  if(outcome==="retain")return "Attunement continues.";
  if(outcome==="end"){
    switch(reason){
      case "death":return "Death ends attunement.";
      case "separation":return "That separation ends attunement.";
      case "prerequisite":return "Losing the prerequisite ends attunement.";
      case "release":return "This rest qualifies for release. No change saved.";
    }
  }
  if(outcome==="blocked"){
    switch(reason){
      case "interrupt":return "The interruption breaks the rest.";
      case "interval":return "Check the rest duration, activity and starting HP.";
      case "begin":return "Keep contact and use a separate rest to identify this item.";
      case "block":return "This item prevents voluntary release.";
      case "capacity":return "No slot available for this copy.";
      case "recipient":return "This character can’t attune to the item.";
    }
  }
  switch(reason){
    case "block":return "Verify whether the item prevents release.";
    case "terminate":return "Verify the item’s prerequisites and any time apart.";
    case "recipient":return "Verify the item’s prerequisites on this character.";
    case "interval":return "Check whether the rest was uninterrupted.";
    default:return "Attunement is uncertain. Check the observations.";
  }
}

function number(raw:string){
  if(!raw)return undefined;
  const n=Number(raw);
  return Number.isSafeInteger(n)&&n>=0?n:undefined;
}

function Observation({selection,attuned,compare,save}:Props){
  const [checked,setChecked]=useState<Selection>();
  const [mode,choose]=useState<Check["intent"]>(attuned?"observe":"begin");
  const [span,setSpan]=useState("unknown");
  const [feet,setFeet]=useState("");
  const [apart,setApart]=useState("");
  const [minutes,setMinutes]=useState("");
  const [hp,setHp]=useState("");
  const [event,setEvent]=useState("");
  const [quiet,confirmQuiet]=useState(false);
  const itemEvent=event==="identify"||event==="contact";
  const [block,setBlock]=useState("");
  const [answer,show]=useState("");
  const [busy,wait]=useState(false);
  const death=span==="death";
  const focus=mode!=="observe"&&!death;
  const distance=number(feet), duration=number(apart);
  const incomplete=(span==="apart"&&(distance==null||duration==null))||
    (focus&&(number(hp)==null||number(minutes)==null));
  async function submit(){
    const check:Check={intent:death?"observe":mode,dead:death};
    if(!death){
      check.no_replacement=true;
      if(attuned&&span==="together")check.separation={min_feet:0,continuous_minutes:0};
      if(attuned&&span==="apart"&&distance!=null&&duration!=null)
        check.separation={min_feet:distance,continuous_minutes:duration};
      if(mode==="release"&&block)check.blocked=block==="yes";
      if(focus){
        check.rest={
          start_points:number(hp), minutes:number(minutes),qualifying_activity:true,
          interruptions:itemEvent?(quiet?[]:undefined):(event?[event]:[]),
        };
        if(mode==="begin"&&!event){
          check.rest.contact=true;
          check.rest.used_for_inspection=false;
        }
        if(event==="contact")check.rest.contact=false;
        if(event==="identify")check.rest.used_for_inspection=true;
      }
    }
    wait(true);show("");setChecked(undefined);
    try{
      const request={...selection,check};
      const reply=await compare(request);
      if(save&&reply.decision!=="unverified"&&reply.complete&&reply.check?.outcome===(attuned?"end":"begin"))
        setChecked(request);
      show(reply.decision!=="unverified"&&reply.check?.reason==="terminate"&&reply.check.outcome==="unknown"&&span==="unknown"
        ?"Report whether the character and item stayed together.":explain(reply));
    }
    catch(error){show(message(error));}
    finally{wait(false);}
  }
  return <div className="inv-rest" onChange={()=>{show("");setChecked(undefined);}}>
    {attuned&&<>
      <label>Since attuning
        <select disabled={busy} value={span} onChange={e=>setSpan(e.target.value)}>
          <option value="together">Kept together</option>
          <option value="apart">Separated</option>
          <option value="unknown">Distance unknown</option>
          <option value="death">Character died</option>
        </select>
      </label>
      {span==="apart"&&<>
        <small>One continuous separation. If uncertain, select Distance unknown.</small>
        <div className="inv-tools">
          <label>At least (ft)<input disabled={busy} type="number" min="0" value={feet} onChange={e=>setFeet(e.target.value)}/></label>
          <label>Minutes apart<input disabled={busy} type="number" min="0" value={apart} onChange={e=>setApart(e.target.value)}/></label>
        </div>
      </>}
      {!death&&<label><input type="checkbox" disabled={busy} checked={mode==="release"}
        onChange={e=>{choose(e.target.checked?"release":"observe");setBlock("");setEvent("");setMinutes("");setHp("");}}/>Check voluntary release</label>}
    </>}
    {focus&&<>
      <div className="inv-tools">
        <label>Starting HP<input disabled={busy} type="number" min="0" value={hp} onChange={e=>setHp(e.target.value)}/></label>
        <label>Rest minutes<input disabled={busy} type="number" min="0" value={minutes} onChange={e=>setMinutes(e.target.value)}/></label>
      </div>
      <label>During rest
        <select disabled={busy} value={event} onChange={e=>{confirmQuiet(false);setEvent(e.target.value);}}>
          <option value="">Uninterrupted</option>
          <option value="takes_damage">Took damage</option>
          <option value="rolls_initiative">Rolled initiative</option>
          <option value="casts_non_cantrip">Cast a leveled spell</option>
          {!attuned&&<option value="identify">Identified this item</option>}
          {!attuned&&<option value="contact">Lost contact</option>}
        </select>
      </label>
      {itemEvent&&<label><input disabled={busy} type="checkbox" checked={quiet}
        onChange={e=>confirmQuiet(e.target.checked)}/>Rest otherwise uninterrupted</label>}
      {attuned&&<label>Release blocked?
        <select disabled={busy} value={block} onChange={e=>setBlock(e.target.value)}>
          <option value="">Unknown</option><option value="yes">Yes</option><option value="no">No</option>
        </select>
      </label>}
    </>}
    {!death&&<small>Checking confirms the character is alive and no one else attuned.
      {focus&&" Activity was light and focused only on this item."}
      {!attuned&&!event&&" Contact was kept throughout, with no identification."}
    </small>}
    <div className="inv-tools">
      <button type="button" disabled={busy||incomplete} onClick={()=>void submit()}>
        {busy?"Checking…":focus?"Check this rest":"Check bond"}
      </button>
    </div>
    <small role="status">{answer}</small>
    {checked&&save&&<div className="inv-tools">
      <button type="button" onClick={()=>{setChecked(undefined);show("");save(checked);}}>
        {attuned?"Record end":"Record attunement"}
      </button>
    </div>}
  </div>;
}

export function ItemInterval(props:Props){
  const [open,toggle]=useState(false);
  return <details onToggle={e=>toggle(e.currentTarget.open)}>
    <summary>{props.attuned?"Check bond or release":"Check a short rest"}</summary>
    {open&&<Observation {...props}/>}
  </details>;
}
