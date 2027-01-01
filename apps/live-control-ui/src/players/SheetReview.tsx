import {OperationDiagnostics,useOperationTrace} from "../planSurface/components/TraceExplorer";
import {useEffect,useRef,useState} from "react";
import type {PDFDocumentProxy} from "pdfjs-dist";
import worker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {ReadingView,type Preview as UploadPreview} from "./Reading";
import {api,acceptUpload,previewUpload,InvalidSheet,sheetUpload,luna,message,original,save,type Catalog,type Snapshot} from "./api";
import {fromFields,numeric,readWidgets,type Sheet} from "./importSheet";
import {SkillChoices,untrained} from "./SkillChoices";
import {ScoreBuilder,manual,sameAssignment} from "./ScoreBuilder";
import {FeatChoices,withoutFeats} from "./FeatChoices";
import {SpellChoices} from "./SpellChoices";
import {ClassPath} from "./ClassPath";
import {GainChoices} from "./GainChoices";
import {Changes,labels} from "./SheetView";

export type Mode="add"|"update"|"source"|"correct";
function Preview({pdf}:{pdf:PDFDocumentProxy}) {
  const ref=useRef<HTMLCanvasElement>(null);
  const [page,setPage]=useState(1), [error,fail]=useState("");
  useEffect(()=>{
    let active=true, cancel:undefined|(()=>void);
    fail("");
    void pdf.getPage(page).then(p=>{
      if (!active || !ref.current) return;
      const canvas=ref.current;
      const viewport=p.getViewport({scale:Math.min(1500/p.getViewport({scale:1}).width,2200/p.getViewport({scale:1}).height)});
      canvas.width=viewport.width;canvas.height=viewport.height;
      const task=p.render({canvas,viewport,annotationMode:1});
      cancel=()=>task.cancel();
      return task.promise;
    }).catch(()=>{if(active)fail("Page unavailable.");});
    return ()=>{active=false;cancel?.();};
  },[pdf,page]);
  return <div className="pc-preview"><div className="pc-row">
    <button type="button" disabled={page===1} onClick={()=>setPage(page-1)} aria-label="Previous page">←</button>
    Page {page} of {pdf.numPages}
    <button type="button" disabled={page===pdf.numPages} onClick={()=>setPage(page+1)} aria-label="Next page">→</button>
  </div>{error&&<p role="alert">{error}</p>}<canvas ref={ref} aria-label={"Source PDF page "+page}/></div>;
}
type Feature={program:string;branch?:string;previous?:string;replace?:Record<string,string>;key:string;rank:number;title:string;count:number;options:Record<string,string>};
type ClassRow={key:string;level:number;options:Record<string,string>;features?:Feature[];equipment?:boolean};

function FeatureComparison({world,body,groups}:{
  world:string;body:Pick<Catalog,'native_world_id'|'binding_version'>&{
    classes:string;level:Sheet['level'];branches:Record<string,string>;before:NonNullable<Sheet['feature_choices']>
  };groups:Feature[]
}){
  const [ids,pick]=useState<string[]>([]);
  const [busy,checking]=useState(false),[result,show]=useState("");
  const active=useRef<AbortController|null>(null);
  useEffect(()=>()=>active.current?.abort(),[]);
  const {before,...input}=body;
  const selected=groups.filter(g=>ids.includes(g.key));
  const available=Object.entries(selected[0]?.replace??{}).filter(([event])=>
    selected.every(g=>g.replace&&Object.hasOwn(g.replace,event)));
  const other=(g:Feature)=>Object.keys(g.options).find(k=>!before.picks[g.key].includes(k))!;
  async function compare(event:string,label:string){
    const after={...before,picks:{...before.picks}};
    for(const group of selected)after.picks[group.key]=[other(group)];
    active.current?.abort();
    const controller=new AbortController();
    active.current=controller;
    checking(true);show("");
    try{
      const response=await api(world,"/class-options",{method:"POST",signal:controller.signal,
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...input,view:"compare_features",event,before,after})});
      const data=await response.json();
      if(data.event!==event||JSON.stringify(data.changed)!==JSON.stringify([...ids].sort()))
        throw Error("Couldn’t verify this change.");
      if(!controller.signal.aborted)show("Allowed after "+label+". The sheet is unchanged.");
    }catch(error){if(!controller.signal.aborted)show(message(error));}
    finally{if(!controller.signal.aborted)checking(false);}
  }
  return <details>
    <summary>Check a swap</summary>
    <small>Try a different choice without recording a rest or editing this draft.</small>
    {groups.map(g=><label key={g.key}><input type="checkbox" disabled={busy}
      checked={ids.includes(g.key)} onChange={e=>{
        show("");pick(e.target.checked?[...ids,g.key]:ids.filter(k=>k!==g.key));
      }}/> {g.options[before.picks[g.key][0]]} → {g.options[other(g)]}</label>)}
    {available.map(([event,source])=><button key={event} type="button" disabled={busy}
      onClick={()=>compare(event,source.replaceAll("_"," "))}>After {source.replaceAll("_"," ")}</button>)}
    {ids.length>0&&!available.length&&<small>No shared time for those changes.</small>}
    <div role="status">{busy?"Checking…":result}</div>
  </details>;
}

function FeaturePicks({world,catalog,rows,sheet,set,disabled}:{
  world:string;catalog:Catalog;
  rows:ClassRow[];sheet:Sheet;set:(sheet:Sheet)=>void;disabled:boolean
}){
  const saved=sheet.feature_choices;
  const entries=rows.flatMap(row=>(row.features??[])
    .filter(g=>!g.branch||sheet.subclasses?.[row.key]===g.branch)
    .map(group=>({owner:row.key,group})));
  if(!entries.length&&!saved)return null;
  const picks=saved?.picks??{};
  const stale=saved&&Object.entries(picks).some(([id,values])=>!entries.some(({group})=>
    group.key===id&&(saved.program===group.program||saved.program===group.previous)&&values.length<=group.count&&
    values.every(value=>Object.hasOwn(group.options,value))));
  function update(program:string,next:Record<string,string[]>){
    const copy={...sheet};
    if(Object.keys(next).length)copy.feature_choices={program,picks:next};
    else delete copy.feature_choices;
    set(copy);
  }
  if(stale)return <div role="alert">These feature choices don’t match the current rules or levels.
    Restore the levels or <button type="button" disabled={disabled}
      onClick={()=>update(saved.program,{})}>Clear feature choices</button>
  </div>;
  const current=entries[0]?.group.program;
  if(saved&&current&&current!==saved.program)return <div>
    These choices still match. <button type="button" disabled={disabled}
      onClick={()=>update(current,picks)}>Use current rules in draft</button>
  </div>;
  const swaps=entries.map(e=>e.group).filter(g=>g.replace&&g.count===1&&
    Object.keys(g.options).length===2&&picks[g.key]?.length===1);
  const body={native_world_id:catalog.native_world_id,binding_version:catalog.binding_version,
    classes:sheet.classes,level:sheet.level,branches:sheet.subclasses??{},before:saved};
  return <div className="pc-feature-picks">
    {entries.map(({owner,group})=>{
      const selected=picks[group.key]??[];
      return <fieldset key={group.key} disabled={disabled}>
        <legend>{owner.charAt(0).toUpperCase()+owner.slice(1)} {group.rank} · {group.title}
          {group.count>1&&" · "+selected.length+" of "+group.count}</legend>
        <div>{Object.entries(group.options).map(([id,label])=>{
          const checked=selected.includes(id);
          return <label key={id}><input type="checkbox" checked={checked}
            disabled={!checked&&group.count>1&&selected.length>=group.count}
            onChange={()=>{
              const next={...picks};
              const values=checked?selected.filter(v=>v!==id):group.count===1?[id]:[...selected,id];
              if(values.length)next[group.key]=values.sort();
              else delete next[group.key];
              update(group.program,next);
            }}/> {label}</label>;
        })}</div>
      </fieldset>;
    })}
    <small>Records choices only. Leave unknown choices blank.</small>
    {saved&&swaps.length>0&&!disabled&&<FeatureComparison key={JSON.stringify(body)} body={{...body,before:saved}} groups={swaps} world={world}/>}
  </div>;
}

export function equipmentContext(s:Sheet){
  const branches=s.subclasses??{};
  const picks=s.feature_choices?.picks??{};
  return JSON.stringify([s.classes,s.level,s.starting_class,
    Object.keys(branches).sort().map(key=>[key,branches[key]]),
    s.feature_choices?.program,Object.keys(picks).sort().map(key=>[key,[...picks[key]].sort()])]);
}

function EquipmentChange({world,body,menus,before,after}:{
  world:string;body:string;menus:EquipmentGroup[];
  before:NonNullable<Sheet['equipment_choices']>;after:NonNullable<Sheet['equipment_choices']>
}){
  const [busy,checking]=useState(false),[result,show]=useState("");
  const active=useRef<AbortController|null>(null);
  useEffect(()=>()=>active.current?.abort(),[]);
  const owners=Object.keys(before.picks).sort();
  if(before.program!==after.program||JSON.stringify(owners)!==JSON.stringify(Object.keys(after.picks).sort()))return null;
  const changed=owners.filter(k=>JSON.stringify([...before.picks[k]].sort())!==JSON.stringify([...after.picks[k]].sort()));
  if(!changed.length)return null;
  const groups=menus.filter(m=>changed.includes(m.key));
  const {event,after:source}=groups[0]??{};
  if(!event||!source||changed.length!==groups.length||groups.some(m=>m.event!==event||m.after!==source||
    before.picks[m.key].length!==m.limit||after.picks[m.key].length!==m.limit))return null;
  const label=source.replaceAll("_"," ");
  async function check(){
    active.current?.abort();
    const controller=new AbortController();
    active.current=controller;
    checking(true);show("");
    try{
      const response=await api(world,"/class-options",{method:"POST",signal:controller.signal,
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...JSON.parse(body),view:"compare_equipment",event,before,after})});
      const data=await response.json();
      if(data.event!==event||JSON.stringify(data.changed)!==JSON.stringify(changed))
        throw Error("Couldn’t verify this swap.");
      if(!controller.signal.aborted)show("Allowed after "+label+". No rest recorded.");
    }catch(error){if(!controller.signal.aborted)show(message(error));}
    finally{if(!controller.signal.aborted)checking(false);}
  }
  return <div>
    <button type="button" disabled={busy} onClick={()=>void check()}>Check swap after {label}</button>
    <small role="status">{busy?"Checking…":result}</small>
  </div>;
}

type EquipmentGroup={event:string;after:string;maximum:number;title:string;track:string;key:string;limit:number;program:string;options:Record<string,string>};
function EquipmentPicks({world,catalog,sheet,set,disabled,baseline}:{
  baseline?:Sheet;
  world:string;catalog:Catalog;sheet:Sheet;set:(s:Sheet)=>void;disabled:boolean
}){
  const [menus,show]=useState<EquipmentGroup[]>(),[error,fail]=useState("");
  const [attempt,load]=useState(0),[filter,search]=useState("");
  const {native_world_id,binding_version}=catalog;
  const {classes,level,starting_class,subclasses,feature_choices,equipment_choices:saved}=sheet;
  const body=JSON.stringify({view:"equipment",native_world_id,binding_version,classes,level,
    starting_class,subclasses,feature_choices});
  useEffect(()=>{
    if(!attempt)return;
    const controller=new AbortController();
    const signal=controller.signal;
    fail("");
    void api(world,"/class-options",{method:"POST",headers:{"Content-Type":"application/json"},body,signal})
      .then(r=>r.json()).then(data=>{if(!signal.aborted)show(data);})
      .catch(e=>{if(!signal.aborted)fail(message(e));});
    return ()=>controller.abort();
  },[world,body,attempt]);
  const picks=saved?.picks??{};
  const stale=saved&&menus&&Object.entries(picks).some(([key,values])=>!menus.some(m=>
    m.key===key&&saved.program===m.program&&values.length<=m.limit&&values.every(id=>Object.hasOwn(m.options,id))));
  function update(program:string,next:Record<string,string[]>){
    const copy={...sheet};
    if(Object.keys(next).length)copy.equipment_choices={program,picks:next};
    else delete copy.equipment_choices;
    set(copy);
  }
  return <details className="pc-feature-picks" onToggle={e=>{if(e.currentTarget.open&&!attempt)load(1);}}>
    <summary>Equipment choices{saved?" · recorded":""}</summary>
    {error?<div>{error} <button type="button" onClick={()=>load(n=>n+1)}>Retry</button></div>:
      !menus?<small>Checking training…</small>:
      stale?<div role="alert">These choices no longer match the levels or training. Restore them or clear the choices.</div>:
      <>
        <input type="search" aria-label="Filter equipment" placeholder="Find a weapon or property"
          value={filter} onChange={e=>search(e.target.value)}
          onKeyDown={e=>{if(e.key==="Enter")e.preventDefault();}}/>
        {menus.map(m=>{
          const selected=picks[m.key]??[];
          const options=Object.entries(m.options).filter(([id,label])=>
            selected.includes(id)||label.toLowerCase().includes(filter.trim().toLowerCase()));
          return <fieldset key={m.key} disabled={disabled}>
            <legend>{m.track.charAt(0).toUpperCase()+m.track.slice(1)} · {m.title} · {selected.length} of {m.limit}</legend>
            {m.after&&<small>Swap up to {m.maximum} after {m.after.replaceAll("_"," ")}.</small>}
            {!options.length&&<small>{filter?"No matches.":"Check the starting class and training first."}</small>}
            <div>{options.map(([id,label])=>{
              const checked=selected.includes(id);
              return <label key={id}><input type="checkbox" checked={checked}
                disabled={!checked&&selected.length>=m.limit}
                onChange={()=>{
                  const next={...picks};
                  const values=checked?selected.filter(v=>v!==id):[...selected,id];
                  if(values.length)next[m.key]=values.sort();
                  else delete next[m.key];
                  update(m.program,next);
                }}/> {label}</label>;
            })}</div>
          </fieldset>;
        })}
        <small>Choose the full set for each class you know. Leave the others blank.</small>
        {!disabled&&saved&&baseline?.equipment_choices&&equipmentContext(sheet)===equipmentContext(baseline)&&
          <EquipmentChange key={JSON.stringify([baseline.equipment_choices,saved])}
            world={world} body={body} menus={menus} before={baseline.equipment_choices} after={saved}/>}
      </>}
    {saved&&<button type="button" disabled={disabled} onClick={()=>update(saved.program,{})}>Clear equipment choices</button>}
  </details>;
}

function withoutChoices(sheet:Sheet){
  const next={...sheet};
  delete next.class_path;
  delete next.starting_class;
  delete next.subclasses;
  delete next.feature_choices;
  delete next.equipment_choices;
  return next;
}

// Keyed by World binding and rank fields. A response for an old draft
// must never offer choices for a new one.
function ClassChoices({world,catalog,sheet,set,ordering,markOrder,baseline}:{
  baseline?:Sheet;
  ordering:boolean;markOrder:(v:boolean)=>void;
  world:string;catalog:Catalog;sheet:Sheet;set:(s:Sheet)=>void
}){
  const [rows,show]=useState<ClassRow[]>(),[error,fail]=useState("");
  const [attempt,load]=useState(0);
  const {native_world_id,binding_version}=catalog;
  const {classes,level,starting_class,subclasses}=sheet;
  const recorded=!!starting_class||!!sheet.equipment_choices||!!sheet.feature_choices||!!Object.keys(subclasses??{}).length;
  useEffect(()=>{
    if(!attempt)return;
    const controller=new AbortController();
    const signal=controller.signal;
    fail("");
    void api(world,"/class-options",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({native_world_id,binding_version,classes,level}),signal})
      .then(r=>r.json()).then(data=>{if(!signal.aborted)show(data);})
      .catch(e=>{if(!signal.aborted)fail(message(e));});
    return ()=>controller.abort();
  },[attempt,world,native_world_id,binding_version,classes,level]);
  if(!recorded&&(!classes.trim()||!level))return null;
  const unavailable=rows&&((starting_class&&(rows.length<2||!rows.some(r=>r.key===starting_class)))||
    Object.entries(subclasses??{}).some(([k,v])=>!rows.some(r=>r.key===k&&Object.hasOwn(r.options,v))));
  const change=(owner:string,value:string)=>{
    const next={...sheet}, picks={...subclasses};
    if(value)picks[owner]=value;
    else delete picks[owner];
    if(Object.keys(picks).length)next.subclasses=picks;
    else delete next.subclasses;
    set(next);
  };
  const title=(key:string)=>key.charAt(0).toUpperCase()+key.slice(1);
  return <details className="pc-choices" onToggle={e=>{if(e.currentTarget.open&&!attempt)load(1);}}>
    <summary>Class choices{recorded?" · recorded":""}</summary>
    {error?<div>{error} <button type="button" onClick={()=>load(n=>n+1)}>Retry</button></div>:
      !rows?<small>Checking class levels…</small>:<>
        {unavailable&&<p role="alert">The recorded choices don’t fit these levels. Restore the previous levels or clear the choices.</p>}
        {rows.length>1&&<label>Starting class
          <select disabled={ordering} value={starting_class??""} onChange={e=>{
            const next={...sheet};
            if(e.target.value)next.starting_class=e.target.value;
            else delete next.starting_class;
            set(next);
          }}>
            <option value="">Unknown</option>
            {rows.map(r=><option key={r.key} value={r.key}>{title(r.key)}</option>)}
          </select></label>}
        {rows.length>1&&starting_class&&rows.some(r=>r.key===starting_class)&&
          <ClassPath world={world} catalog={catalog} sheet={sheet} rows={rows} set={set} mark={markOrder}/>}
        {rows.map(({key,options})=>Object.entries(options).map(([value,label])=>
          <label key={value} className="pc-subclass-pick"><input type="checkbox" disabled={ordering} checked={subclasses?.[key]===value}
            onChange={e=>change(key,e.target.checked?value:"")}/> {label}</label>))}
        <FeaturePicks world={world} catalog={catalog} rows={rows} sheet={sheet} set={set} disabled={ordering}/>
        {(sheet.equipment_choices||rows.some(r=>r.equipment))&&<EquipmentPicks
          baseline={baseline} key={JSON.stringify([starting_class,subclasses,sheet.feature_choices])}
          world={world} catalog={catalog} sheet={sheet} set={set} disabled={ordering}/>}
        {rows.length===1&&!rows[0].equipment&&!rows[0].features?.length&&!Object.keys(rows[0].options).length&&<small>No subclass choice at this level.</small>}
      </>}
    {recorded&&<button type="button" disabled={ordering} onClick={()=>set(withoutChoices(sheet))}>Clear class choices</button>}
  </details>;
}

function Fields({sheet:p,set,extras=false,choices,building}:{sheet:Sheet;building?:boolean;set:(s:Sheet)=>void;extras?:boolean;choices?:React.ReactNode}) {
  const numbers=["level","ac","max_hp","current_hp","initiative","proficiency","gold"];
  return <div className="pc-fields">{["name","player","classes","level","species","background","ac","max_hp","current_hp","initiative","speed","proficiency","gold"].filter(k=>!extras||!["name","player","level"].includes(k)).map(k=>{
    const number=numbers.includes(k);
    return <label key={k}>{labels[k]}{["name","level"].includes(k)?" *":""}
      <input disabled={building&&(k==="level"||k==="background"||k==="classes"||k==="species")} type={number?"number":"text"} required={k==="level"||k==="name"} maxLength={256}
        min={k==="level"?1:number && !["initiative","proficiency"].includes(k)?0:undefined}
        max={k==="level"?20:undefined} placeholder={k==="player"?"Optional":"Unknown"}
        value={String(p[k as keyof Sheet]??"")} onChange={e=>set({...(k==="background"?manual(p):p),[k]:number?numeric(e.target.value):e.target.value})}/></label>;
  })}
  {choices}
  {(["abilities","saves","senses","skills"] as const).map(k=><details key={k}><summary>{labels[k]} values</summary>
    <div className="pc-fields">{Object.entries(p[k]).map(([field,n])=><label key={field}>{field}
      <input type="number" disabled={building&&k==="abilities"} value={n??""} onChange={e=>set({...(k==="abilities"&&p.level===1?manual(p):p),[k]:{...p[k],[field]:numeric(e.target.value)}})}/></label>)}</div>
  </details>)}
  {(["attacks","spellcasting","inventory"] as const).map(k=><label className="pc-wide" key={k}>{labels[k]}
    <textarea rows={3} maxLength={k==="spellcasting"?16000:8000} value={p[k]} onChange={e=>set({...p,[k]:e.target.value})}/></label>)}</div>;
}

export function SheetReview({mode,world,catalog,prior,close,done}:{
  mode:Mode;world:string;catalog:Catalog;prior?:Snapshot;close:()=>void;done:(s:Snapshot,notice?:string)=>void;
}) {
  const dialog=useRef<HTMLDialogElement>(null), pending=useRef<Blob|null>(null);
  const [trace,inspect]=useOperationTrace(world);
  const [file,setFile]=useState<File>(), [pdf,setPdf]=useState<PDFDocumentProxy>();
  const [draft,setDraft]=useState<Sheet>(), [busy,work]=useState(""), [error,fail]=useState("");
  const [building,mark]=useState(false),[selecting,markSkills]=useState(false);
  const [electing,markFeats]=useState(false);
  const [gaining,markGains]=useState(false);
  const [ordering,markOrder]=useState(false);
  const [picking,markPicking]=useState(false);
  const choosing=picking||building||selecting||electing||gaining||ordering;
  const [levelFree,chooseProfile]=useState(mode==="correct"&&prior?.sheet.level===null);
  const [target,link]=useState(prior?.pc_id??""), [retry,setRetry]=useState(false);
  const [preview,show]=useState<UploadPreview>(),[approve,confirmReading]=useState(false);
  const [controller,cancellable]=useState<AbortController>();
  async function bounded<T,>(run:(signal:AbortSignal)=>Promise<T>){
    const operation=new AbortController();
    cancellable(operation);
    const timer=setTimeout(()=>operation.abort(Error("Reading timed out. Try again.")),30000);
    try{
      const cancelled=new Promise<never>((_,reject)=>operation.signal.addEventListener("abort",
        ()=>reject(operation.signal.reason),{once:true}));
      return await Promise.race([run(operation.signal),cancelled]);
    }finally{clearTimeout(timer);cancellable(undefined);}
  }
  function cancel(){
    if(controller)controller.abort(Error("Reading cancelled."));
    else if(!busy)close();
  }
  useEffect(()=>()=>controller?.abort(),[controller]);
  const readOnly=mode==="source";
  useEffect(()=>{
    const element=dialog.current!;
    element.showModal();
    let active=true;
    if((readOnly||mode==="correct")&&prior){
      work("Opening saved PDF…");
      void original(world,prior).then(f=>{if(active)setFile(f);}).catch(e=>{if(active){fail(message(e));work("");}});
    }
    return ()=>{active=false;element.close();};
  },[world,mode,prior,readOnly]);
  useEffect(()=>{
    if(!file)return;
    let active=true,destroy:(()=>Promise<void>)|undefined;
    work("Reading PDF…");fail("");setDraft(undefined);setPdf(undefined);
    async function load(f:File) {
      if(f.size>20*1024*1024)throw Error("Choose a PDF of 20 MiB or less.");
      const lib=await import("pdfjs-dist");
      lib.GlobalWorkerOptions.workerSrc=worker;
      const data=await f.arrayBuffer();
      if(!active)return;
      const task=lib.getDocument({data,enableXfa:false});
      destroy=()=>task.destroy();
      const doc=await task.promise;
      if(!active)return;
      setPdf(doc);
      if(readOnly)return;
      const p=mode==="correct"&&prior?prior.sheet:await readWidgets(doc).catch(()=>fromFields([]));
      if(active)setDraft({...p,player:prior?.sheet.player??""});
    }
    void load(file).catch(()=>{if(active)fail("Could not open this PDF. Try a readable, unlocked export.");})
      .finally(()=>{if(active)work("");});
    return ()=>{active=false;void destroy?.().catch(()=>{});};
  },[file,mode,prior,readOnly]);
  async function previewReading(){
    if(!file||busy)return;
    work("Organizing printed fields…");fail("");
    try{show(await bounded(signal=>previewUpload(world,catalog,file,signal)));}
    catch(e){fail(message(e));}finally{work("");}
  }
  async function scan(){
    if(!file)return;
    inspect(undefined);work("Reading pages with Luna…");fail("");
    try{const s=await luna(world,file,inspect);if(s.level!=null)chooseProfile(false);setDraft({...s,player:draft?.player??""});}
    catch(e){fail(message(e));}finally{work("");}
  }
  async function submit(){
    if(choosing||!draft||!file||busy||!draft.name.trim()||(!levelFree&&!draft.level))return;
    work("Saving sheet…");fail("");
    try{
      pending.current??=sheetUpload({sheet:levelFree?{...manual(untrained(withoutFeats(withoutChoices(draft)))),spell_rosters:undefined,level:null}:draft,...(levelFree?{level_free:true}:{}),expected:prior?.revision??0,pc_id:target||null,
        native_world_id:catalog.native_world_id,binding_version:catalog.binding_version,
        graph_revision:catalog.graph_revision,operation_id:crypto.randomUUID()},file);
      const saved=await save(world,pending.current);
      let notice="";
      if(preview&&approve){
        work("Sheet saved. Checking the reviewed reading…");
        try{await bounded(signal=>acceptUpload(world,catalog,saved,preview,signal));}
        catch{notice="Reading unconfirmed. Check Actions & features on this revision. Do not upload again.";}
      }
      done(saved,notice);
    }catch(e){if(!retry&&e instanceof InvalidSheet)pending.current=null;fail(message(e));setRetry(!!pending.current);}finally{work("");}
  }
  function update(next:Sheet){
    if(draft&&(next.classes!==draft.classes||next.level!==draft.level||next.starting_class!==draft.starting_class)){
      next={...next};delete next.class_path;
    }
    const changed=draft&&(next.background!==draft.background||next.classes!==draft.classes||next.level!==draft.level||
      next.species!==draft.species||JSON.stringify(next.class_path?.order)!==JSON.stringify(draft.class_path?.order)||
      JSON.stringify(next.subclasses)!==JSON.stringify(draft.subclasses));
    const revised=draft&&next.level!==1&&next.elective_choices&&
      !sameAssignment(next.starting_scores,draft.starting_scores);
    setDraft(changed||revised?withoutFeats(untrained(next)):next);
  }
  const choices=catalog.characters.filter(c=>!catalog.sheets.some(s=>s.pc_id===c.id));
  return <dialog ref={dialog} aria-label="Player sheet" onCancel={e=>{e.preventDefault();if(!picking)cancel();}}>
    <div className="pc-row"><h2>{{add:"Add player",source:"Sheet source",update:"Review new version",correct:"Correct sheet"}[mode]}</h2>
      <button className="pc-push" disabled={!!busy&&!controller} aria-label={controller?"Cancel reading":"Close"} onClick={cancel}>×</button></div>
    {prior&&<p>{prior.sheet.name}{prior.sheet.level==null?"":" · Level "+prior.sheet.level} · Revision {prior.revision}</p>}
    {(mode==="add"||mode==="update")&&<label>Character sheet PDF
      <input disabled={!!busy||retry||choosing} type="file" accept="application/pdf,.pdf" onChange={e=>{const f=e.target.files?.[0];if(f){inspect(undefined);chooseProfile(false);setFile(f);show(undefined);confirmReading(false);}}}/></label>}
    {busy&&<p role="status">{busy}</p>}{error&&<p role="alert">{error}</p>}
    {trace?.world_id===world&&<OperationDiagnostics trace={trace}/>}
    <div className={readOnly?"":"pc-split"}>{pdf&&<Preview pdf={pdf}/>}
    {draft&&<form onSubmit={e=>{e.preventDefault();void submit();}}>
      <fieldset disabled={!!busy||retry}>
        {mode==="add"&&<label>World character<select value={target} onChange={e=>link(e.target.value)}>
          <option value="">Create a new player character</option>
          {choices.map(c=><option key={c.id} value={c.id}>{c.name} · {c.id.slice(-8)}</option>)}</select></label>}
        <p>{draft.extraction==="manual"?"No recognized fields. Enter values or use Luna.":"Check the values against the PDF. Blank means unknown."}</p>
        <details><summary>Read with Luna</summary><p>Send all visible pages to OpenAI for extraction. This replaces your edits except the player label.</p>
          <button type="button" disabled={choosing} onClick={scan}>Send pages to Luna</button></details>
        {!preview?<button type="button" onClick={previewReading}>Preview actions &amp; features</button>:
          <section className="pc-paper upload-reading">
            <h3>Printed actions &amp; features</h3>
            <ReadingView inlineNotes={false} {...preview}/>
            {preview.reading.evidence.spans.some(s=>s.text.trim())&&
              <label><input type="checkbox" checked={approve} onChange={e=>confirmReading(e.target.checked)}/>
                Accept this reading when saving the sheet</label>}
          </section>}
        <label><input type="checkbox" disabled={choosing} checked={levelFree} onChange={e=>chooseProfile(e.target.checked)}/>
          This sheet has no level</label>
        {levelFree?<div className="pc-fields">
          <p>Keep the PDF and its reading. History will use revision numbers.</p>
          {draft.elective_choices&&<p>Feat choices won’t carry over to a sheet without levels.</p>}
          {draft.starting_skills&&<p>Starting skill choices won’t carry over to a sheet without levels.</p>}
          {draft.starting_scores&&<p>Starting scores will become manual values.</p>}
          {(draft.starting_class||draft.subclasses||draft.equipment_choices||draft.feature_choices)&&<p>Class choices won’t carry over to a sheet without levels.</p>}
          <label>Character *<input required maxLength={256} value={draft.name}
            onChange={e=>setDraft({...draft,name:e.target.value})}/></label>
          <label>Player<input maxLength={256} value={draft.player}
            onChange={e=>setDraft({...draft,player:e.target.value})}/></label>
          <details><summary>Other saved fields</summary><Fields sheet={draft} set={update} extras/></details>
        </div>:<Fields sheet={draft} set={update} building={choosing} choices={<><fieldset className="pc-wide" disabled={picking||building||selecting||electing||gaining}><ClassChoices baseline={mode==="correct"?prior?.sheet:undefined} ordering={ordering} markOrder={markOrder} world={world} catalog={catalog} sheet={draft} set={update}
          key={JSON.stringify([world,catalog.native_world_id,catalog.binding_version,draft.classes,draft.level])}/></fieldset>
          {!!draft.level&&
            <fieldset className="pc-wide" disabled={picking||ordering||selecting||electing||gaining}><ScoreBuilder world={world} catalog={catalog} sheet={draft} set={update} mark={mark}
              key={JSON.stringify([world,catalog.native_world_id,catalog.binding_version])}/></fieldset>}
          {!!draft.level&&<fieldset className="pc-wide" disabled={picking||ordering||building||selecting||gaining}><FeatChoices world={world} catalog={catalog} sheet={draft} mark={markFeats}
              set={updateFeats=>setDraft(current=>current&&updateFeats(current))}
              key={JSON.stringify([world,catalog.native_world_id,catalog.binding_version,draft.classes,draft.background,draft.level,draft.species,draft.subclasses,draft.starting_scores,draft.class_path])}/></fieldset>}
          {draft.elective_choices?.advances&&<fieldset className="pc-wide" disabled={picking||ordering||building||electing||selecting}>
            <GainChoices world={world} catalog={catalog} sheet={draft} mark={markGains}
              key={JSON.stringify([world,catalog.native_world_id,catalog.binding_version,draft.starting_scores,
                draft.level,draft.classes,draft.background,draft.species,draft.subclasses,draft.class_path,draft.elective_choices.choices])}
              set={gains=>setDraft(current=>current?.elective_choices?
                {...current,elective_choices:{...current.elective_choices,gains}}:current)}/>
          </fieldset>}
          {!!draft.level&&<fieldset className="pc-wide" disabled={picking||ordering||building||electing||gaining}><SkillChoices world={world} catalog={catalog} sheet={draft} mark={markSkills}
              set={skills=>setDraft(current=>current&&(skills?{...current,starting_skills:skills}:untrained(current)))}
              key={JSON.stringify([world,catalog.native_world_id,catalog.binding_version,draft.classes,draft.background,draft.level,draft.species,draft.subclasses,draft.starting_scores,draft.starting_class,draft.class_path,draft.elective_choices])}/></fieldset>}
          {!!draft.level&&<fieldset className="pc-wide" disabled={ordering||building||selecting||electing||gaining}>
            <SpellChoices priorGrants={mode==="correct"&&prior?.sheet.feature_choices?
              Object.keys(prior.sheet.spell_rosters??{}).filter(k=>{
                const source=prior.progression?.selection?.[k];
                return !source||prior.progression?.benefits_unverified||!!source.benefits?.length;
              }):undefined} baseline={mode==="correct"?prior?.sheet.spell_rosters:undefined} sheet={draft} world={world} catalog={catalog} mark={markPicking} set={update}
              key={JSON.stringify([world,catalog.native_world_id,catalog.binding_version,draft.classes,draft.level,draft.starting_class,draft.subclasses,draft.feature_choices])}/>
          </fieldset>}</>}/>}
        {(prior?.sheet.spell_rosters||draft.spell_rosters)&&(levelFree||!draft.spell_rosters)&&<p>Spell lists removed. Printed spells stay separate.</p>}
        {prior?.sheet.class_path&&(levelFree||!draft.class_path)&&<p>Level order removed from this revision.</p>}
        {prior?.sheet.elective_choices?.gains&&(levelFree||!draft.elective_choices?.gains)&&<p>HP gains removed from this revision.</p>}
        {!levelFree&&prior?.sheet.elective_choices&&!draft.elective_choices&&<p>Feat choices removed. Choose again or keep only printed values.</p>}
        {!levelFree&&prior?.sheet.starting_skills&&!draft.starting_skills&&<p>Training choices removed. Choose skills again or keep only printed values.</p>}
        {prior&&<Changes before={prior.sheet} after={levelFree?{...manual(untrained(withoutFeats(withoutChoices(draft)))),spell_rosters:undefined,level:null}:draft}/>}
      </fieldset>
      {mode==="add"&&!target&&<p>Save creates a graph PC named {draft.name||"…"}. The sheet and player label stay private.</p>}
      {retry&&<p>Retry uses the same request. Close and refresh the roster before starting a different save.</p>}
      {picking&&<p role="status">Apply or cancel your spell choices to save.</p>}
      {building&&<p role="status">Apply or discard your starting scores to save.</p>}
      {gaining&&<p role="status">Apply or discard HP gains to save.</p>}
      {electing&&<p role="status">Apply or discard your feats to save.</p>}
      {selecting&&<p role="status">Apply or discard your starting skills to save.</p>}
      <button className="pc-gold" disabled={choosing||!!busy||!draft.name.trim()||(!levelFree&&!draft.level)}>
        {retry?"Retry save":prior?"Save new version":"Save to roster"}</button>
    </form>}</div>
  </dialog>;
}
