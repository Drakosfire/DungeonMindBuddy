import {useEffect,useLayoutEffect,useRef,useState} from "react";
import {api,type Catalog,type SourceChoices} from "./api";
import {ReplacementRules} from "./Spells";
import type {Sheet,SpellRoster} from "./importSheet";

type Source=Pick<SourceChoices,"change"|"cantrip_change">&{rank:number;book:boolean;cantrips:number;prepared:number;options:{id:string;label:string;tier:number}[]};
type Menu={program:string;sources:Record<string,Source>};
const title=(owner:string)=>owner.charAt(0).toUpperCase()+owner.slice(1);

function Picker({owner,menu,program,saved,apply,cancel}:{
  owner:string;menu:Source;program:string;saved?:SpellRoster;apply:(list:SpellRoster)=>void;cancel:()=>void;
}){
  const [search,filter]=useState("");
  const [selectedOnly,showSelected]=useState(false);
  const [ids,select]=useState(()=>new Set(saved?[...saved.cantrips,...saved.prepared]:[]));
  const [book,confirm]=useState(false);
  const picked=menu.options.filter(o=>ids.has(o.id));
  const cantrips=picked.filter(o=>!o.tier).map(o=>o.id);
  const prepared=picked.filter(o=>o.tier).map(o=>o.id);
  const visible=(selectedOnly?picked:menu.options).filter(o=>o.label.toLowerCase().includes(search.trim().toLowerCase()));
  const ready=prepared.length===menu.prepared&&cantrips.length===menu.cantrips&&(!menu.book||book);
  return <div className="pc-spell-picker" onKeyDown={event=>{
    if(event.key==="Escape"){event.preventDefault();event.stopPropagation();cancel();}
  }}>
    <strong>{title(owner)} · {menu.rank}</strong>
    <ReplacementRules label={title(owner)} source={menu}/>
    <div className="pc-row" aria-live="polite">
      {!!menu.cantrips&&<>Cantrips {cantrips.length}/{menu.cantrips} · </>}
      Prepared {prepared.length}/{menu.prepared}
      <button type="button" aria-pressed={selectedOnly} onClick={()=>{showSelected(!selectedOnly);filter("");}}>{selectedOnly?"Show all":"Selected"}</button>
    </div>
    {picked.length!==ids.size&&<small role="alert">Some prior choices are unavailable. Applying this list drops them.</small>}
    <input autoFocus type="search" aria-label="Find a spell" placeholder="Find a spell" value={search}
      onChange={e=>filter(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")e.preventDefault();}}/>
    <div className="pc-spell-options">
      {!visible.length&&<small>{selectedOnly?"No matching selections.":"No matching options at this class level."}</small>}
      {visible.map(({id,label,tier})=><label key={id}>
        <input type="checkbox" checked={ids.has(id)}
          disabled={!ids.has(id)&&(tier?prepared.length>=menu.prepared:cantrips.length>=menu.cantrips)}
          onChange={e=>{
            const next=new Set(ids);
            if(e.target.checked)next.add(id);else next.delete(id);
            if(tier)confirm(false);
            select(next);
          }}/>
        {label}<small>{tier?"Level "+tier:"Cantrip"}</small>
      </label>)}
    </div>
    {menu.book&&<label><input type="checkbox" checked={book} disabled={prepared.length!==menu.prepared}
      onChange={e=>confirm(e.target.checked)}/> These prepared spells are in the spellbook</label>}
    <div className="pc-row">
      <button type="button" onClick={cancel}>Cancel</button>
      <button type="button" disabled={!ready} onClick={()=>apply({program,rank:menu.rank,cantrips,prepared,
        ...(menu.book?{collection:prepared}:{})})}>Use list</button>
    </div>
  </div>;
}

type Budget={within_limit:boolean;removed:number;allowance:number;growth:number};

function CheckChange({world,catalog,sheet,owner,before,after}:{
  world:string;catalog:Catalog;sheet:Sheet;owner:string;before:SpellRoster;after:SpellRoster;
}){
  const [result,show]=useState<{prepared:Budget;cantrips?:Budget}>();
  const [busy,work]=useState(false);
  const [error,fail]=useState("");
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  const moment=before.rank===after.rank?"refresh":"advance";

  async function compare(){
    const controller=new AbortController();
    pending.current=controller;
    const {signal}=controller;
    fail("");work(true);
    try{
      const response=await api(world,"/class-options",{method:"POST",signal,headers:{"Content-Type":"application/json"},
        body:JSON.stringify({native_world_id:catalog.native_world_id,binding_version:catalog.binding_version,
          classes:sheet.classes,level:sheet.level,view:"compare_spells",owner,moment,before,after})});
      const data=await response.json();
      const valid=(row:Budget)=>row&&typeof row.within_limit==="boolean"&&
        [row.allowance,row.removed,row.growth].every(n=>Number.isInteger(n)&&n>=0);
      if(!valid(data?.prepared)||(after.cantrips.length?!valid(data.cantrips):data.cantrips!==undefined))
        throw Error("Spell comparison unavailable. Retry.");
      if(!signal.aborted)show(data);
    }catch(e){
      if(!signal.aborted)fail(e instanceof Error?e.message:"Couldn’t compare these lists.");
    }finally{if(!signal.aborted)work(false);}
  }
  const describe=(name:string,row:Budget)=><div role={row.within_limit?"status":"alert"}>
    {name} · {row.removed} replaced, {row.allowance} allowed{row.growth?" · "+row.growth+" new":""}
    {!row.within_limit&&" · Over limit"}
  </div>;
  const event=moment==="refresh"?"Long Rest":title(owner)+" level gain";
  return result?<div>
    <small>{event} · Compared with saved list</small>
    {result.cantrips&&describe("Cantrips",result.cantrips)}
    {describe("Prepared",result.prepared)}
    {(!result.prepared.within_limit||result.cantrips?.within_limit===false)&&"Edit your choices or keep this as a sheet correction."}
  </div>:<>
    <button type="button" disabled={busy} onClick={compare}>{busy?"Checking…":"Check "+event}</button>
    {error&&<small role="alert">{error}</small>}
  </>;
}

// One draft per class. Remount when class levels or the World binding change.
export function SpellChoices({world,catalog,sheet,set,mark,baseline}:{
  baseline?:Sheet["spell_rosters"];
  world:string;catalog:Catalog;sheet:Sheet;set:(s:Sheet)=>void;mark:(v:boolean)=>void;
}){
  const [attempt,load]=useState(0);
  const [menu,show]=useState<Menu>();
  const [error,fail]=useState("");
  const [owner,edit]=useState("");
  const {native_world_id,binding_version}=catalog;
  const {classes,level,spell_rosters:saved}=sheet;

  useEffect(()=>{
    if(!attempt)return;
    const controller=new AbortController();
    const {signal}=controller;
    fail("");
    void api(world,"/class-options",{method:"POST",headers:{"Content-Type":"application/json"},signal,
      body:JSON.stringify({native_world_id,binding_version,classes,level,view:"spells"})})
      .then(r=>r.json()).then(data=>{if(!signal.aborted)show(data);})
      .catch(e=>{if(!signal.aborted)fail(e.message||"Unable to load spell lists.");});
    return ()=>controller.abort();
  },[world,native_world_id,binding_version,classes,level,attempt]);

  const returnKey=useRef("");
  const trigger=useRef<HTMLButtonElement>(null);
  useLayoutEffect(()=>{
    if(!owner&&returnKey.current){
      trigger.current?.focus();
      returnKey.current="";
    }
  },[owner]);
  function choose(key:string){
    if(!key)returnKey.current=owner;
    edit(key);mark(!!key);
  }
  function record(key:string,list?:SpellRoster){
    const next={...sheet}, updated={...saved};
    if(list)updated[key]=list;else delete updated[key];
    if(Object.keys(updated).length)next.spell_rosters=updated;
    else delete next.spell_rosters;
    set(next);choose("");
  }
  if(Object.values(saved??{}).some(p=>p.collection&&p.collection.length>p.prepared.length))
    return <p role="alert">This sheet has unprepared spells in its spellbook. Saving with this book is unavailable until spellbook editing returns.</p>;
  const owners=[...new Set([...Object.keys(menu?.sources??{}),...Object.keys(saved??{})])];
  return <details className="pc-choices" onToggle={e=>{if(e.currentTarget.open&&!attempt)load(1);}}>
    <summary>Spell lists{saved?" · recorded":""}</summary>
    {error?<div role="alert">{error} <button type="button" onClick={()=>load(n=>n+1)}>Retry</button></div>:
      !menu?<small>Checking class levels…</small>:!owners.length?<small>No class spell list at this level.</small>:
      <small>Record current choices. Leave spells granted by other features out.</small>}
    {owner&&menu?<Picker owner={owner} menu={menu.sources[owner]} program={menu.program}
      saved={saved?.[owner]} apply={list=>record(owner,list)} cancel={()=>choose("")}/>:
      owners.map(key=>{
        const source=menu?.sources[key], prior=saved?.[key], original=baseline?.[key];
        return <div key={key} className="pc-row">
          {source?<button ref={key===returnKey.current?trigger:undefined} type="button" onClick={()=>choose(key)}>{prior?"Edit":"Choose"} {title(key)} spells</button>:title(key)}
          {prior&&menu&&(!source||prior.rank!==source.rank||prior.program!==menu.program)&&<small>Review changed list</small>}
          {original&&prior&&source&&menu&&prior.rank===source.rank&&prior.program===menu.program&&
            original.program===menu.program&&[0,1].includes(prior.rank-original.rank)&&
            JSON.stringify(original)!==JSON.stringify(prior)&&
            <CheckChange key={JSON.stringify([original,prior])} before={original} after={prior}
              owner={key} world={world} catalog={catalog} sheet={sheet}/>}
          {prior&&<button type="button" onClick={()=>record(key)}>Clear {title(key)} list</button>}
        </div>;
      })}
  </details>;
}
