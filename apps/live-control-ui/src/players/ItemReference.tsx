import {useEffect,useState} from "react";
import {api} from "./api";

export type SourceChoice = {
  title:string;
  pdf_page:number;
  evidence:string;
  requirement:"required"|"restricted"|"no_header_requirement";
};
export type CopyReference = SourceChoice & {source:string;instance?:string};

type Pinned={world:string;sheetQuery:string;choice:CopyReference};
export type Witness={feature:string;spell:string}|{bond:string};
type Finding={classes:string[];missing:string[];witness?:Witness};

export function qualification(witness?:Witness){
  if(!witness)return "";
  return "bond" in witness?`Prerequisite met · ${witness.bond} selected`:
    `Prerequisite met · ${witness.feature} grants ${witness.spell}`;
}

function Requirement({world,sheetQuery,choice}:Pinned){
  const [result,show]=useState<Finding|null>();
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    let current=true;
    const q=new URLSearchParams(sheetQuery);
    q.set("source",choice.source);
    q.set("evidence",choice.evidence);
    void api(world,"/inventory/recipient?"+q).then(r=>r.json()).then(body=>{
      if(current)show(body);
    }).catch(()=>{if(current)show(null);});
    return ()=>{current=false;};
  },[world,sheetQuery,choice.source,choice.evidence,attempt]);
  const found=result?.classes.map(name=>name.charAt(0).toUpperCase()+name.slice(1)).join(", ");
  const missing=result?.missing??[];
  if(result===null)return <div className="inv-tools">
    <small role="status">Couldn’t check this sheet.</small>
    <button type="button" title="Retry prerequisite check" aria-label="Retry prerequisite check"
      onClick={()=>{show(undefined);retry(n=>n+1);}}>↻</button>
  </div>;
  return <small role="status">
    {result===undefined?"Checking attunement requirements…":
      result?.witness?qualification(result.witness):
      found?"Meets the class requirement · "+found:
      missing.includes("spell_source")?"Check for spellcasting from a feature or trait. A spell list alone can’t verify its source.":
      missing.includes("species")?"Check species or select an active item in the slot check.":
      "Class requirement unverified. Check the item’s rules."}
  </small>;
}

export function Recipient(props:Pinned){
  const {world,sheetQuery,choice}=props;
  if(choice.requirement!=="restricted")return null;
  return <Requirement key={JSON.stringify([world,sheetQuery,choice.source,choice.evidence])} {...props}/>;
}

export function ItemReference({world,initial,sheetQuery}:{world:string;initial?:CopyReference;sheetQuery:string}){
  const [selected,select]=useState(initial);
  const [query,search]=useState("");
  const [choices,show]=useState<Record<string,SourceChoice>>();
  const [state,set]=useState<"idle"|"busy"|"error">("idle");
  async function load(){
    if(choices||state==="busy")return;
    set("busy");
    try{
      show(await (await api(world,"/inventory/references")).json());
      set("idle");
    }catch{set("error");}
  }
  const results=Object.entries(choices??{}).filter(([,entry])=>
    entry.title.toLowerCase().includes(query.trim().toLowerCase())
  ).sort(([,a],[,b])=>a.title.localeCompare(b.title));
  return <><details className="full inv-reference" onToggle={e=>{
    if(e.currentTarget.open&&!selected)void load();
  }}>
    <summary>{selected?"One copy · "+selected.title:"Identify a single item"}</summary>
    {selected?<div className="inv-tools">
      <input type="hidden" name="reference" value={selected.source}/>
      <input type="hidden" name="referenceEvidence" value={selected.evidence}/>
      <small>SRD 5.2.1 · PDF p. {selected.pdf_page}</small>
      <button type="button" onClick={()=>{select(undefined);search("");void load();}}>Remove reference</button>
    </div>:<>
      <small>Choose the rule for one physical item. This won’t attune it or activate its effects.</small>
      {state==="busy"&&<small role="status">Loading item references…</small>}
      {state==="error"&&<button type="button" onClick={()=>void load()}>Retry item references</button>}
      {choices&&<>
        <input type="search" aria-label="Search item references" placeholder="Find an SRD item" value={query}
          onKeyDown={e=>{if(e.key==="Enter")e.preventDefault();}} onChange={e=>search(e.target.value)}/>
        {!results.length&&<small role="status">No matching item.</small>}
        <div className="inv-results">
          {results.map(([source,choice])=><button type="button" key={source} onClick={e=>{
            const count=e.currentTarget.form?.elements.namedItem("quantity");
            if(count instanceof HTMLInputElement&&!count.value)count.value="1";
            select({...choice,source});
            const details=e.currentTarget.closest("details");
            if(details){details.open=false;details.querySelector("summary")?.focus();}
          }}>{choice.title} <small>p. {choice.pdf_page}</small></button>)}
        </div>
      </>}
    </>}
  </details>
  {selected&&selected.source!==initial?.source&&selected.requirement==="restricted"&&
    <div className="full"><Recipient world={world} sheetQuery={sheetQuery} choice={selected}/></div>}
  </>;
}
