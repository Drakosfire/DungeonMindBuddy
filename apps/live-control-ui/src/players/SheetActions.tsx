import {useEffect,useState} from "react";
import worker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {original,type Snapshot} from "./api";

type Column={fieldName?:string;fieldValue?:unknown};
export function actionSections(pages:Column[][]){
  function collect(pattern:RegExp){
    return pages.flatMap(page=>page.filter(c=>pattern.test(c.fieldName?.trim()??"")&&typeof c.fieldValue==="string")
      .sort((a,b)=>a.fieldName!.localeCompare(b.fieldName!,"en",{numeric:true}))
      .map(c=>String(c.fieldValue).trim()).filter(Boolean)).join("\n").replace(/\r\n?/g,"\n");
  }
  const parts=collect(/^Actions\d*$/i).split(/^[ \t]*===\s*(ACTIONS|BONUS ACTIONS|REACTIONS|SPECIAL|OTHER ACTIONS)\s*===[ \t]*$/gim);
  const sections=[];
  for(let i=0;i<parts.length;i+=2){
    const title=(parts[i-1]||"Actions").toLowerCase().replace(/^./,c=>c.toUpperCase());
    const text=parts[i].trim().split(/\n[ \t]*\n+/).map(p=>p.replace(/[ \t]*\n[ \t]*/g," ")).join("\n");
    if(text)sections.push({title,text});
  }
  return {sections,features:collect(/^FeaturesTraits\d+$/i)};
}

// Read the exact saved revision, including sheets imported before action support.
export function SheetActions({world,record}:{world:string;record:Snapshot}){
  const [result,setResult]=useState<ReturnType<typeof actionSections>>();
  const [failed,fail]=useState(false);
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    let active=true,dispose:(()=>Promise<void>)|undefined;
    async function load(){
      const file=await original(world,record);
      const data=await file.arrayBuffer();
      if(!active)return;
      const hash=await crypto.subtle.digest("SHA-256",data);
      const digest=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,"0")).join("");
      if(digest!==record.digest)throw Error("Source changed");
      const lib=await import("pdfjs-dist");
      if(!active)return;
      lib.GlobalWorkerOptions.workerSrc=worker;
      const task=lib.getDocument({data,enableXfa:false});
      dispose=()=>task.destroy();
      const pdf=await task.promise;
      const pages:Column[][]=[];
      for(let i=1;i<=pdf.numPages&&active;i++){
        pages.push(await (await pdf.getPage(i)).getAnnotations());
      }
      if(active){setResult(actionSections(pages));fail(false);}
    }
    void load().catch(()=>{if(active)fail(true);}).finally(()=>{void dispose?.();dispose=undefined;});
    return ()=>{active=false;void dispose?.();dispose=undefined;};
  },[world,record,attempt]);
  if(failed)return <p>Actions unavailable. <button onClick={()=>{fail(false);retry(attempt+1);}}>Retry actions</button></p>;
  if(!result)return <p>Reading actions…</p>;
  return <>
    {!result.sections.length&&<><h3>Actions</h3><p>No action fields found. Check View source.</p></>}
    {result.sections.map(({title,text},i)=><section key={i}><h3>{title}</h3>
      {text.split(/\n+/).map((line,j)=><p key={j}>{line}</p>)}</section>)}
    {result.features&&<details><summary>Features &amp; traits</summary><div className="pc-lines">{result.features}</div></details>}
  </>;
}
