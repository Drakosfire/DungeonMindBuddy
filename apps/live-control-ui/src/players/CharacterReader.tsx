import {Availability} from "./Availability";
import {ReadingReview} from "./ReadingReview";
import {useEffect,useState} from "react";
import {message,readCharacter,type SavedReading,type Catalog,type Snapshot} from "./api";
import {ReadingView} from "./Reading";
import {SheetActions} from "./SheetActions";

type Props={world:string;catalog:Catalog;record:Snapshot};
export function CharacterReader(props:Props){
  const {world,catalog,record}=props;
  const key=JSON.stringify([world,catalog.native_world_id,catalog.binding_version,record.operation_id]);
  return <Reader key={key} {...props}/>;
}

function Reader({world,catalog,record}:Props){
  const [data,set]=useState<SavedReading|null>();
  const [error,fail]=useState("");
  const [request,retry]=useState({preview:false});
  const [legacy,showLegacy]=useState(false);
  useEffect(()=>{
    let active=true;
    // Avoid duplicate requests on StrictMode mount.
    void Promise.resolve().then(async()=>{
      if(!active)return;
      try{
        const result=await readCharacter(world,catalog,record,request.preview);
        if(active)set(result);
      }catch(e){if(active)fail(message(e));}
    });
    return ()=>{active=false;};
  },[world,catalog,record,request]);
  function load(preview:boolean){fail("");set(undefined);retry({preview});}
  if(legacy)return <><button onClick={()=>showLegacy(false)}>Back to reading</button>
    <SheetActions world={world} record={record}/></>;
  if(!data)return <section>
    <h3>Actions &amp; features</h3>
    {error?<><p role="alert">{error}</p><button onClick={()=>load(request.preview)}>Retry reading</button></>:
      data===null?<button onClick={()=>load(true)}>Preview actions &amp; features</button>:
      <p role="status">{request.preview?"Organizing the saved sheet…":"Checking saved reading…"}</p>}
    {(error||data===null)&&<button onClick={()=>showLegacy(true)}>Read action fields from PDF</button>}
  </section>;
  return <>
    <h3>Actions &amp; features</h3>
    <p>{data.reading.interpretation.review==="draft"?"Preview · Check against the printed sheet. ":""}
      Printed limits don’t track remaining uses.</p>
    <Availability key={data.reading.interpretation.version} world={world} catalog={catalog} record={record} reading={data.reading}/>
    <ReadingView {...data}/>
    <ReadingReview key={data.base+":"+data.reading.interpretation.version} world={world} catalog={catalog} record={record} data={data} reload={load}/>
  </>;
}
