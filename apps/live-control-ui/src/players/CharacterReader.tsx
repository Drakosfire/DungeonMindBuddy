import {Spells} from "./Spells";
import {Availability} from "./Availability";
import {ReadingReview} from "./ReadingReview";
import {useEffect,useState} from "react";
import {InvalidSheet,PreviewUnavailable,message,readCharacter,type SavedReading,type Catalog,type Snapshot} from "./api";
import {ReadingView} from "./Reading";
import {SheetActions} from "./SheetActions";

type Props={world:string;catalog:Catalog;record:Snapshot};
export function CharacterReader(props:Props){
  const {world,catalog,record}=props;
  const key=JSON.stringify([world,catalog.native_world_id,catalog.binding_version,record.operation_id,record.digest]);
  return <Reader key={key} {...props}/>;
}

function Reader({world,catalog,record}:Props){
  const [data,set]=useState<SavedReading|null>();
  const [error,fail]=useState("");
  const [request,retry]=useState({preview:false});
  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    // Avoid duplicate requests on StrictMode mount.
    void Promise.resolve().then(async()=>{
      if(signal.aborted)return;
      try{
        const saved=request.preview?null:await readCharacter(world,catalog,record,false,signal);
        if(signal.aborted)return;
        if(saved){set(saved);return;}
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
  },[world,catalog,record,request]);
  function load(preview:boolean){fail("");set(undefined);retry({preview});}
  if(!data)return <section>
    {(error||data===null)&&<Spells raw={record.sheet.spellcasting}/>}
    <h3>Actions &amp; features</h3>
    {error?<><p role="alert">{error}</p><button onClick={()=>load(request.preview)}>Retry reading</button></>:
      data===null?<SheetActions world={world} record={record}/>:
      <p role="status">Loading actions…</p>}
    {request.preview&&(error||data===null)&&<button onClick={()=>load(false)}>Back to saved reading</button>}
  </section>;
  return <>
    <Spells raw={record.sheet.spellcasting} reading={data.reading}/>
    <h3>Actions &amp; features</h3>
    <Availability key={data.reading.interpretation.version} world={world} catalog={catalog} record={record} reading={data.reading}/>
    <ReadingView inlineNotes={false} {...data}/>
    <ReadingReview key={data.base+":"+data.reading.interpretation.version} world={world} catalog={catalog} record={record} data={data} reload={load}/>
  </>;
}
