import {PreparedActor} from "../combat/preparedTurn";
import {combatSheetRead} from "./combatSheetRead";
import {Spells} from "./Spells";
import {Availability} from "./Availability";
import {ReadingReview} from "./ReadingReview";
import {useContext,useEffect,useState} from "react";
import {InvalidSheet,PreviewUnavailable,message,readCharacter,type SavedReading,type Catalog,type Snapshot} from "./api";
import {ReadingView} from "./Reading";
import {SheetActions} from "./SheetActions";

export type ReaderProps={
  world:string;catalog:Catalog;record:Snapshot;
  turnPending?:boolean;
  combatSpells?:(reading?:SavedReading["reading"])=>React.ReactNode;
};
export function CharacterReader(props:ReaderProps){
  const {world,catalog,record}=props;
  const key=JSON.stringify([world,catalog.native_world_id,catalog.binding_version,record.operation_id,record.digest]);
  return <Reader key={key} {...props}/>;
}

function Reader({world,catalog,record,combatSpells,turnPending}:ReaderProps){
  const combat=!!combatSpells;
  const prepared=useContext(PreparedActor);
  const [savedData,set]=useState<SavedReading|null|undefined>(()=>prepared?.reading.peek());
  // Keep the inspected printed row mounted while retiring the old reading.
  const [owner,replace]=useState(prepared?.scope);
  if(owner!==prepared?.scope){
    replace(prepared?.scope);
    set(prepared?.reading.peek());
  }
  const data=turnPending?undefined:savedData;
  const [error,fail]=useState("");
  const [showSource,reveal]=useState(!combat);
  const [request,retry]=useState({preview:false});
  useEffect(()=>{
    fail("");
    if(turnPending){set(undefined);return;}
    const controller=new AbortController();
    const {signal}=controller;
    // Avoid duplicate requests on StrictMode mount.
    void Promise.resolve().then(async()=>{
      if(signal.aborted)return;
      try{
        const read=()=>prepared?.reading.read()??readCharacter(world,catalog,record,false,signal,undefined,!combat&&record.sheet.level!=null);
        const saved=request.preview?null:await combatSheetRead(read,()=>!signal.aborted);
        if(signal.aborted)return;
        // Opening a Combat document must never stage a new reading.
        if(saved||combat){set(saved);return;}
        // Preview stages the pinned source without accepting it. Only extraction
        // failures may fall back. Identity and access errors must stay visible.
        try{
          const draft=await readCharacter(world,catalog,record,true,signal);
          if(!signal.aborted)set(draft?.reading.view.groups.length?draft:null);
        }catch(e){
          if(!(e instanceof InvalidSheet||e instanceof PreviewUnavailable))throw e;
          if(!signal.aborted)set(null);
        }
      }catch(e){if(!signal.aborted)fail(message(e));}
    });
    return ()=>controller.abort();
  },[world,catalog,record,request,combat,turnPending,prepared?.scope]);
  function load(preview:boolean){fail("");set(undefined);retry({preview});}
  if(!data)return <>
    {combatSpells?combatSpells():(error||data===null)&&<Spells record={record} raw={record.sheet.spellcasting}/>}
    <details key="actions" open={data!==null||showSource} onToggle={e=>{
      if(data===null&&e.currentTarget.open)reveal(true);
    }}><summary>Actions &amp; features</summary>
    {error?<><p role="alert">{error}</p><button onClick={()=>load(request.preview)}>Retry reading</button></>:
      data===null?showSource&&<SheetActions world={world} record={record}/>:
      <p role="status" tabIndex={-1} className="pc-reading-pending">{combat?"Loading spells and features…":"Loading actions…"}</p>}
    {request.preview&&(error||data===null)&&<button onClick={()=>load(false)}>Back to saved reading</button>}
    </details>
    {combat&&data===null&&<p>Review this revision in Players to enable sheet actions.</p>}
  </>;
  return <>
    {combatSpells?combatSpells(data.reading):<Spells record={record} raw={record.sheet.spellcasting} reading={data.reading}
      action={id=>data.capabilities?.[id]?{note:<small>{data.capabilities[id]==="bound"?
        "Sheet match · Check availability in Combat":"No direct cast · Check source, preparation or feature grants"}</small>}:undefined}/>}
    <details key="actions" open><summary>Actions &amp; features</summary>
    <Availability key={data.reading.interpretation.version} world={world} catalog={catalog} record={record} reading={data.reading}/>
    {data.reading.view&&<ReadingView foldGroups inlineNotes={false} {...data}/>}
    </details>
    {!combat&&<ReadingReview key={data.base+":"+data.reading.interpretation.version} world={world} catalog={catalog} record={record} data={data} reload={load}/>}
  </>;
}
