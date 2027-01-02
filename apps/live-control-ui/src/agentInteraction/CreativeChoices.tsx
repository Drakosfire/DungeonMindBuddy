import {useEffect,useRef,useState} from 'react';
import {creativeChoices,type CreativeEntry,type CreativeChoice,type CreativeChange} from '../api/conversationLibraryApi';
import './CreativeChoices.css';

function Lines({title,values,onChange}:{title:string;values:string[];onChange:(items:string[])=>void}){
  return <fieldset><legend>{title}</legend>
    {values.map((value,i)=><div className="gm-lines" key={i}>
      <textarea rows={2} aria-label={title+' '+(i+1)} value={value} onChange={e=>onChange(values.map((v,j)=>i===j?e.target.value:v))}/>
      <button type="button" aria-label={'Remove '+title+' '+(i+1)} onClick={()=>onChange(values.filter((_,j)=>i!==j))}>×</button>
    </div>)}
    <button type="button" onClick={()=>onChange([...values,''])}>Add</button>
  </fieldset>;
}

function Editor({entry,mode,submit,cancel}:{entry:CreativeEntry;mode:'correct'|'supersede';submit:(change:CreativeChange)=>void;cancel:()=>void}){
  const [draft,set]=useState<CreativeChoice>(mode==='correct'?entry.choice:{adopted:'',rejected:[],unresolved:[]});
  const exclusion='scene' in draft;
  const emptyConstraint=!exclusion && !('adopted' in draft) && !draft.rejected.some(x=>x.trim());
  return <form onSubmit={e=>{
    e.preventDefault();
    if(emptyConstraint)return;
    const replacement=exclusion?draft:{...draft,rejected:draft.rejected.filter(x=>x.trim()),unresolved:draft.unresolved.filter(x=>x.trim())};
    submit({entry,operation:mode,replacement});
  }}>
    {mode==='supersede'&&<label>Replace with<select value={exclusion?'exclude':'idea'}
      onChange={e=>set(e.target.value==='exclude'?{scene:'',avoid:''}:{adopted:'',rejected:[],unresolved:[]})}>
      <option value="idea">A new choice</option><option value="exclude">A scene exclusion</option>
    </select></label>}
    {exclusion?<>
      <label>Scene<textarea required value={draft.scene} onChange={e=>set({...draft,scene:e.target.value})}/></label>
      <label>Leave out<textarea required value={draft.avoid} onChange={e=>set({...draft,avoid:e.target.value})}/></label>
    </>:<>
      {'adopted' in draft && <label>Use in prep<textarea required rows={3} value={draft.adopted} onChange={e=>set({...draft,adopted:e.target.value})}/></label>}
      <Lines title="Leave out" values={draft.rejected} onChange={rejected=>set({...draft,rejected})}/>
      <Lines title="Still open" values={draft.unresolved} onChange={unresolved=>set({...draft,unresolved})}/>
    </>}
    {emptyConstraint&&<p role="status">Keep at least one item to leave out, or cancel and choose Forget.</p>}
    <div className="gm-actions"><button type="submit" disabled={emptyConstraint}>Save choice</button><button type="button" onClick={cancel}>Cancel</button></div>
  </form>;
}

export function CreativeChoices({worldId,open}:{worldId:string;open:(source:CreativeEntry["origins"][number])=>void}){
  const [rows,setRows]=useState<CreativeEntry[]>([]);
  const [busy,setBusy]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [editing,setEditing]=useState<{id:string;mode:'correct'|'supersede'|'forget'}>();
  const pending=useRef<AbortController|null>(null);
  async function load(change?:CreativeChange){
    if(pending.current)return;
    const request=new AbortController();
    pending.current=request;
    setBusy(true);setError('');setNotice('');
    try{
      const items=await creativeChoices(worldId,request.signal,change);
      if(request.signal.aborted)return;
      setRows(items);setEditing(undefined);
      if(change)setNotice(change.operation==='forget'?'Choice forgotten.':change.operation==='undo'?'Previous choice restored.':'Choice saved.');
    }catch{
      if(!request.signal.aborted){
        setRows([]);setEditing(undefined);
        setError(change?'Couldn’t confirm this change. Reload before trying again.':'Couldn’t load GM choices.');
      }
    }finally{
      if(pending.current===request){pending.current=null;setBusy(false);}
    }
  }
  useEffect(()=>{void load();return ()=>{pending.current?.abort();pending.current=null;};},[worldId]);
  return <div className="gm-choices" aria-label="GM choices" role="region" aria-busy={busy}>
    <p>Private notes for future prep in this World. These choices don’t establish what happened in play.</p>
    {busy&&<p role="status">{rows.length?'Saving…':'Loading choices…'}</p>}
    {notice&&<p role="status">{notice}</p>}
    {error&&<div role="alert">{error} <button onClick={()=>void load()}>Reload</button></div>}
    {!busy&&!error&&!rows.length&&<p>No choices recorded here yet.</p>}
    {!busy&&rows.map(entry=>{
      const {choice:c,adoption_id:id}=entry;
      const mode=editing?.id===id?editing.mode:null;
      return <article key={id}>
        <small>{'scene' in c?'Scene exclusion':'GM choice'} · {new Date(entry.revised_at).toLocaleString()}</small>
        {mode!=='correct'&&<>
        {'scene' in c?<><h3>{c.scene}</h3><p><strong>Leave out</strong> {c.avoid}</p></>:<>
          <h3>{c.adopted ?? 'Ruled out'}</h3>
          {c.rejected.map(value=><p key={value}><strong>Leave out</strong> {value}</p>)}
          {c.unresolved.map(value=><p key={value}><strong>Still open</strong> {value}</p>)}
        </>}
        <details><summary>Source messages</summary><div className="gm-actions">
          {entry.origins.map((o,i)=><button key={o.turn} disabled={!!editing} onClick={()=>open(o)}>
            {i===0?'Offer':i===1?'Decision':'Revision '+(i-1)} · Message {o.sequence}</button>)}
        </div></details></>}
        {mode==='forget'?<>
          <p>Stop using this choice in future chats? The original conversation and private revision history will remain. This cannot be undone.</p>
          <div className="gm-actions"><button onClick={()=>void load({entry,operation:'forget'})}>Forget choice</button><button onClick={()=>setEditing(undefined)}>Cancel</button></div>
        </>:mode?<Editor entry={entry} mode={mode} submit={load} cancel={()=>setEditing(undefined)}/>:!editing&&
          <div className="gm-actions">
            <button onClick={()=>setEditing({id,mode:'correct'})}>Edit</button>
            <button onClick={()=>setEditing({id,mode:'supersede'})}>Replace</button>
            {entry.can_undo&&<button onClick={()=>void load({entry,operation:'undo'})}>Undo</button>}
            <button onClick={()=>setEditing({id,mode:'forget'})}>Forget</button>
          </div>}
      </article>;
    })}
  </div>;
}
