import {useState} from "react";
import {acceptance,acceptReading,InvalidSheet,message,type Catalog,type Correction,type SavedReading,type Snapshot} from "./api";
import type {Entry} from "./Reading";

export function ReadingReview({world,catalog,record,data,reload,saving}:{
  world:string;catalog:Catalog;record:Pick<Snapshot,"pc_id"|"revision"|"digest">;data:SavedReading;reload:(preview:boolean)=>void;saving?:(active:boolean)=>void;
}){
  const {entries,links,review}=data.reading.interpretation;
  const [busy,work]=useState(false),[error,fail]=useState("");
  const [pending,retain]=useState<ReturnType<typeof acceptance>>();
  const [mode,choose]=useState("label"),[relation,relate]=useState("spends");
  const [filter,search]=useState(""),[other,findOther]=useState("");
  const spans=new Map(data.reading.evidence.spans.map(s=>[s.id,s]));
  const byId=new Map(entries.map(e=>[e.id,e]));
  const editable=links.filter(l=>l.kind!=="contains");
  function name(e:Entry){
    const ref=e.refs[0];
    const span=spans.get(typeof ref==="string"?ref:ref[0])!;
    return e.label+" · p. "+span.page+" · "+(span.locator.field||"Region")+" · "+e.id;
  }
  const choices=entries.filter(e=>e.refs.some(ref=>typeof ref!=="string"));
  const matches=choices.filter(e=>name(e).toLowerCase().includes(filter.trim().toLowerCase()));
  async function submit(changes:Correction[]){
    if(busy)return;
    const body=pending??acceptance(catalog,record,data,changes);
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),30000);
    saving?.(true);work(true);fail("");
    try{
      await acceptReading(world,body,controller.signal);
      reload(false);
    }catch(e){
      if(e instanceof InvalidSheet)retain(undefined);
      else retain(body);
      fail(message(e));
    }finally{clearTimeout(timer);saving?.(false);work(false);}
  }
  if(!choices.length)return <p>Check the PDF before accepting. No text entries were found.</p>;
  const draft=review==="draft";
  return <div className="reading-review">
    {error&&<p role="alert">{error}</p>}
    {pending?<><p>The save is unconfirmed. Retry the same request or check the latest reading.</p>
      <button disabled={busy} onClick={()=>submit([])}>Retry same save</button>
      <button disabled={busy} onClick={()=>reload(false)}>Check latest reading</button></>:
    <>
      {draft&&<button disabled={busy} onClick={()=>submit([])}>Accept reading</button>}
      <details>
        <summary>{draft?"Correct and accept reading":"Correct reading"}</summary>
        <p>Corrections stay private to this revision. They keep the printed wording and don’t create a level.</p>
        <form onSubmit={event=>{
          event.preventDefault();
          const form=new FormData(event.currentTarget);
          const value=(key:string)=>String(form.get(key)??"").trim();
          const target=value("target"),assertion=value("assertion");
          if(!assertion){fail("Describe your correction.");return;}
          void submit([{assertion,change:mode==="label"?{kind:"label",target,replacement:value("replacement")}:
            mode==="remove"?{kind:"remove",target}:
            {kind:"relation",target:target||"owner-"+crypto.randomUUID(),origin:value("origin"),destination:value("destination"),
              relationship:relation,amount:value("amount")||undefined,trigger:value("trigger")||undefined,
              condition:value("condition")||undefined}}]);
        }}>
          <fieldset disabled={busy}>
            <label>Correction<select value={mode} onChange={e=>choose(e.target.value)}>
              <option value="label">Rename entry</option><option value="add">Add link</option>
              {!!editable.length&&<><option value="edit">Replace link</option><option value="remove">Remove link</option></>}
            </select></label>
            {(mode==="edit"||mode==="remove")&&<label>Existing link<select name="target" required>
              <option value="">Choose link</option>
              {editable.map(l=><option key={l.id} value={l.id}>{name(byId.get(l.from)!)} {l.kind} {name(byId.get(l.to)!)} · {l.facts.map(f=>f.key+" "+(f.value!=null?(typeof f.value==="object"?f.value.expression:f.value):f.printed||f.state)).join(" · ")} · {l.id}</option>)}
            </select></label>}
            {mode!=="remove"&&<>
              <label>Find entry<input type="search" value={filter} onChange={e=>search(e.target.value)}/></label>
              <label>Entry<select key={mode+filter} name={mode==="label"?"target":"origin"} required>
                <option value="">Choose entry</option>
                {matches.map(e=><option key={e.id} value={e.id}>{name(e)}</option>)}
              </select></label>
              {mode==="label"?<label>New label<input name="replacement" required maxLength={512}/></label>:<>
                <label>Relationship<select value={relation} onChange={e=>relate(e.target.value)}>
                  <option value="spends">Spends</option><option value="restores">Restores</option>
                  <option value="requires">Requires</option><option value="grants">Grants</option>
                  <option value="alternate-description">Same entry, another description</option>
                </select></label>
                <label>Find related entry<input type="search" value={other} onChange={e=>findOther(e.target.value)}/></label>
                <label>Related entry<select key={"dest"+other} name="destination" required>
                  <option value="">Choose related entry</option>
                  {choices.filter(e=>name(e).toLowerCase().includes(other.trim().toLowerCase())).map(e=><option key={e.id} value={e.id}>{name(e)}</option>)}
                </select></label>
                {(relation==="spends"||relation==="restores")&&<label>Amount<input name="amount" required maxLength={512}/></label>}
                {relation==="restores"&&<label>When<input name="trigger" required maxLength={512}/></label>}
                {relation!=="alternate-description"&&<label>Condition (optional)<input name="condition" maxLength={512}/></label>}
              </>}
            </>}
            <label>Owner note<input name="assertion" required maxLength={512}/></label>
            <button>{draft?"Accept with correction":"Save correction"}</button>
          </fieldset>
        </form>
      </details>
      {!draft&&<button disabled={busy} onClick={()=>reload(true)}>Reinterpret saved source</button>}
    </>}
    {busy&&<p role="status">Saving reading…</p>}
  </div>;
}
