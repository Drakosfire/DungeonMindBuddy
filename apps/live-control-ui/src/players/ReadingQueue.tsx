import {useEffect,useRef,useState} from "react";
import {InvalidSheet,message,readCharacter,readingInventory,type Catalog,type ProgressRow,type SavedReading} from "./api";
import {ReadingView} from "./Reading";
import {ReadingReview} from "./ReadingReview";

export function ReadingQueue({world,catalog,close}:{
  world:string;catalog:Catalog;close:(changed:boolean)=>void;
}){
  const dialog=useRef<HTMLDialogElement>(null);
  const job=useRef<AbortController|null>(null);
  const changed=useRef(false);
  const [saving,setSaving]=useState(false);
  const [failed,mark]=useState(new Set<ProgressRow>());
  const [rows,setRows]=useState<ProgressRow[]>([]);
  const [busy,working]=useState("Checking revisions…"),[error,fail]=useState("");
  const [current,show]=useState<{row:ProgressRow;data:SavedReading}>();
  function stop(){
    job.current?.abort();
    job.current=null;
    working("");
  }
  async function run(label:string,operation:(signal:AbortSignal)=>Promise<void>){
    job.current?.abort();
    const request=new AbortController();
    job.current=request;
    working(label);fail("");
    try{await operation(request.signal);}
    catch(e){if(!request.signal.aborted)fail(message(e));}
    finally{if(job.current===request)stop();}
  }
  function refresh(){
    show(undefined);setRows([]);mark(new Set());
    return run("Checking revisions…",async signal=>{
      const list=await readingInventory(world,catalog,signal);
      if(!signal.aborted)setRows(list);
    });
  }
  useEffect(()=>{
    const element=dialog.current!;
    element.showModal();
    void refresh();
    return ()=>{job.current?.abort();job.current=null;element.close();};
  },[world,catalog]);
  const missing=rows.filter(row=>!row.base);
  const accepted=rows.filter(row=>row.version).length;
  function prepare(){
    void run("Preparing…",async signal=>{
      for(const [i,row] of missing.entries()){
        if(signal.aborted)return;
        working("Preparing "+(i+1)+" of "+missing.length+" · "+row.name);
        let draft;
        try{draft=await readCharacter(world,catalog,row,true,signal);}
        catch(e){
          if(signal.aborted)return;
          if(!(e instanceof InvalidSheet))throw e;
          mark(items=>new Set(items).add(row));
          continue;
        }
        if(signal.aborted)return;
        if(!draft)throw Error("Preview unavailable. Refresh progress.");
        setRows(list=>list.map(item=>item===row?{...row,base:draft.base,
          version:draft.reading.interpretation.review==="accepted"?draft.reading.interpretation.version:null,
          exceptions:draft.exceptions.length,unresolved:draft.reading.interpretation.unresolved.length}:item));
      }
    });
  }
  function open(row:ProgressRow,preview=false){
    void run("Opening revision…",async signal=>{
      const data=await readCharacter(world,catalog,row,preview,signal,preview?undefined:row.base??undefined);
      if(signal.aborted)return;
      if(!data)throw Error("Reading changed. Refresh progress.");
      show({row,data});
    });
  }
  function exit(){
    if(saving)return;
    stop();
    close(changed.current);
  }
  const title=(row:ProgressRow)=>row.name+(row.level?" · Level "+row.level:"")+" · v"+row.revision;
  return <dialog ref={dialog} aria-label="Review saved sheets" onCancel={e=>{e.preventDefault();exit();}}>
    <div className="pc-row"><h2>Review saved sheets</h2>
      <button className="pc-push" disabled={saving} aria-label="Close review" onClick={exit}>×</button></div>
    {busy&&<p role="status">{busy}</p>}
    {error&&<p role="alert">{error}</p>}
    {current?<><button disabled={saving} onClick={refresh}>← All revisions</button>
      <section className="pc-paper">
        <h3>{title(current.row)}</h3>
        <ReadingView {...current.data}/>
        {!busy&&<ReadingReview key={current.data.base+":"+current.data.reading.interpretation.version}
          world={world} catalog={catalog} record={current.row} data={current.data} saving={active=>{if(active)changed.current=true;setSaving(active);}}
          reload={preview=>{if(preview)open(current.row,true);else{changed.current=true;void refresh();}}}/>}
      </section></>:<>
      <p>Prepare private drafts from saved PDFs. No external model, sheet changes or automatic acceptance.
        Pause or close at any time. Completed drafts stay here for review.</p>
      <p>{rows.length} revisions · {accepted} accepted · {rows.length-accepted-missing.length} to review · {missing.length} unprepared</p>
      <div className="pc-row">
        {busy?<button onClick={stop}>Pause</button>:<>
          {!!missing.length&&<button className="pc-gold" onClick={prepare}>Prepare {missing.length} remaining</button>}
          <button onClick={refresh}>Refresh progress</button>
        </>}
      </div>
      {rows.map(row=><div className="pc-row pc-review-item" key={JSON.stringify([row.pc_id,row.revision])}>
        <span>{title(row)}<small>{row.base?
          (row.version?"Accepted":"Draft")+" · "+row.exceptions+" extraction issues · "+row.unresolved+" source notes":
          failed.has(row)?"Check PDF · preparation failed":"Unprepared"}</small></span>
        <button disabled={!!busy} className="pc-push" aria-label={(row.base?"Review ":"Prepare ")+title(row)} onClick={()=>open(row,!row.base)}>
          {row.base?"Review":"Prepare this revision"}</button>
      </div>)}
    </>}
  </dialog>;
}
