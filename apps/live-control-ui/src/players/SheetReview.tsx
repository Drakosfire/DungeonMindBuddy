import {OperationDiagnostics,type OperationTrace} from "../planSurface/components/TraceExplorer";
import {useEffect,useRef,useState} from "react";
import type {PDFDocumentProxy} from "pdfjs-dist";
import worker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {ReadingView,type Preview as UploadPreview} from "./Reading";
import {acceptUpload,previewUpload,InvalidSheet,sheetUpload,luna,message,original,save,type Catalog,type Snapshot} from "./api";
import {fromFields,numeric,readWidgets,type Sheet} from "./importSheet";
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
function Fields({sheet:p,set,extras=false}:{sheet:Sheet;extras?:boolean;set:(s:Sheet)=>void}) {
  const numbers=["level","ac","max_hp","current_hp","initiative","proficiency","gold"];
  return <div className="pc-fields">{["name","player","classes","level","species","background","ac","max_hp","current_hp","initiative","speed","proficiency","gold"].filter(k=>!extras||!["name","player","level"].includes(k)).map(k=>{
    const number=numbers.includes(k);
    return <label key={k}>{labels[k]}{["name","level"].includes(k)?" *":""}
      <input type={number?"number":"text"} required={k==="level"||k==="name"} maxLength={256}
        min={k==="level"?1:number && !["initiative","proficiency"].includes(k)?0:undefined}
        max={k==="level"?20:undefined} placeholder={k==="player"?"Optional":"Unknown"}
        value={String(p[k as keyof Sheet]??"")} onChange={e=>set({...p,[k]:number?numeric(e.target.value):e.target.value})}/></label>;
  })}
  {(["abilities","saves","senses","skills"] as const).map(k=><details key={k}><summary>{labels[k]} values</summary>
    <div className="pc-fields">{Object.entries(p[k]).map(([field,n])=><label key={field}>{field}
      <input type="number" value={n??""} onChange={e=>set({...p,[k]:{...p[k],[field]:numeric(e.target.value)}})}/></label>)}</div>
  </details>)}
  {(["attacks","spellcasting","inventory"] as const).map(k=><label className="pc-wide" key={k}>{labels[k]}
    <textarea rows={3} maxLength={k==="spellcasting"?16000:8000} value={p[k]} onChange={e=>set({...p,[k]:e.target.value})}/></label>)}</div>;
}

export function SheetReview({mode,world,catalog,prior,close,done}:{
  mode:Mode;world:string;catalog:Catalog;prior?:Snapshot;close:()=>void;done:(s:Snapshot,notice?:string)=>void;
}) {
  const dialog=useRef<HTMLDialogElement>(null), pending=useRef<Blob|null>(null);
  const [trace,inspect]=useState<OperationTrace>();
  const [file,setFile]=useState<File>(), [pdf,setPdf]=useState<PDFDocumentProxy>();
  const [draft,setDraft]=useState<Sheet>(), [busy,work]=useState(""), [error,fail]=useState("");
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
    if(!draft||!file||busy||!draft.name.trim()||(!levelFree&&!draft.level))return;
    work("Saving sheet…");fail("");
    try{
      pending.current??=sheetUpload({sheet:levelFree?{...draft,level:null}:draft,...(levelFree?{level_free:true}:{}),expected:prior?.revision??0,pc_id:target||null,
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
    }catch(e){if(e instanceof InvalidSheet)pending.current=null;fail(message(e));setRetry(!!pending.current);}finally{work("");}
  }
  const choices=catalog.characters.filter(c=>!catalog.sheets.some(s=>s.pc_id===c.id));
  return <dialog ref={dialog} aria-label="Player sheet" onCancel={e=>{e.preventDefault();cancel();}}>
    <div className="pc-row"><h2>{{add:"Add player",source:"Sheet source",update:"Review new version",correct:"Correct sheet"}[mode]}</h2>
      <button className="pc-push" disabled={!!busy&&!controller} aria-label={controller?"Cancel reading":"Close"} onClick={cancel}>×</button></div>
    {prior&&<p>{prior.sheet.name}{prior.sheet.level==null?"":" · Level "+prior.sheet.level} · Revision {prior.revision}</p>}
    {(mode==="add"||mode==="update")&&<label>Character sheet PDF
      <input disabled={!!busy||retry} type="file" accept="application/pdf,.pdf" onChange={e=>{const f=e.target.files?.[0];if(f){inspect(undefined);chooseProfile(false);setFile(f);show(undefined);confirmReading(false);}}}/></label>}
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
          <button type="button" onClick={scan}>Send pages to Luna</button></details>
        {!preview?<button type="button" onClick={previewReading}>Preview actions &amp; features</button>:
          <section className="pc-paper upload-reading">
            <h3>Printed actions &amp; features</h3>
            <ReadingView inlineNotes={false} {...preview}/>
            {preview.reading.evidence.spans.some(s=>s.text.trim())&&
              <label><input type="checkbox" checked={approve} onChange={e=>confirmReading(e.target.checked)}/>
                Accept this reading when saving the sheet</label>}
          </section>}
        <label><input type="checkbox" checked={levelFree} onChange={e=>chooseProfile(e.target.checked)}/>
          This sheet has no level</label>
        {levelFree?<div className="pc-fields">
          <p>Keep the PDF and its reading. History will use revision numbers.</p>
          <label>Character *<input required maxLength={256} value={draft.name}
            onChange={e=>setDraft({...draft,name:e.target.value})}/></label>
          <label>Player<input maxLength={256} value={draft.player}
            onChange={e=>setDraft({...draft,player:e.target.value})}/></label>
          <details><summary>Other saved fields</summary><Fields sheet={draft} set={setDraft} extras/></details>
        </div>:<Fields sheet={draft} set={setDraft}/>}
        {prior&&<Changes before={prior.sheet} after={levelFree?{...draft,level:null}:draft}/>}
      </fieldset>
      {mode==="add"&&!target&&<p>Save creates a graph PC named {draft.name||"…"}. The sheet and player label stay private.</p>}
      {retry&&<p>Retry uses the same request. Close and refresh the roster before starting a different save.</p>}
      <button className="pc-gold" disabled={!!busy||!draft.name.trim()||(!levelFree&&!draft.level)}>
        {retry?"Retry save":prior?"Save new version":"Save to roster"}</button>
    </form>}</div>
  </dialog>;
}
