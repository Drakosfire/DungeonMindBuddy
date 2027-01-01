import {useState} from "react";
import {api} from "./api";

export type SourceChoice = {
  title:string;
  pdf_page:number;
  evidence:string;
  requirement:"required"|"restricted"|"no_header_requirement";
};
export type CopyReference = SourceChoice & {source:string};

export function ItemReference({world,initial}:{world:string;initial?:CopyReference}){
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
  return <details className="full inv-reference" onToggle={e=>{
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
  </details>;
}
