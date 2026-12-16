import {useEffect,useRef,useState} from "react";
import {listSessionEvidence,readSessionEvidence,type SessionEvidenceIndexItem,type SessionEvidenceRef} from "./sessionEvidenceApi";
type PickerProps = {
 worldId: string;
 targetKey: string;
 onChange: (refs: SessionEvidenceRef[]) => void;
 disabled?: boolean;
};

export function SessionEvidencePicker(props: PickerProps) {
 const storageKey = `dmb.ingestion.session-evidence.${props.worldId}.${props.targetKey}`;
 return <ScopedPicker key={storageKey} {...props} storageKey={storageKey}/>;
}

function ScopedPicker({worldId,storageKey:key,onChange,disabled=false}: PickerProps & {storageKey:string}) {
 const [items,setItems]=useState<SessionEvidenceIndexItem[]>([]);
 const [selected,setSelected]=useState<SessionEvidenceRef[]>([]);
 const [error,setError]=useState<string|null>(null);
 const [selecting,setSelecting]=useState<string|null>(null);
 const [requested,setRequested]=useState(false);
 const [loading,setLoading]=useState(true);
 const selectionEpoch=useRef(0);
 const restored=useRef<SessionEvidenceRef[]>([]);

 useEffect(()=>{
  try {
   const stored=JSON.parse(localStorage.getItem(key)??"[]");
   if(!Array.isArray(stored)||stored.length>3)throw new Error("Invalid saved session attachment selection");
   for(const value of stored){
    if(typeof value?.run_id!=="string"||!Number.isInteger(value.review_revision)||value.review_revision<1||!/^[a-f0-9]{64}$/.test(value.sha256))
     throw new Error("Invalid saved session attachment");
   }
   restored.current=stored;
   setSelected(stored);
   onChange(stored);
  } catch(cause) {
   onChange([]);
   setError(cause instanceof Error?cause.message:"Session evidence unavailable");
  }
  return ()=>{selectionEpoch.current+=1};
 },[key]);

 useEffect(()=>{
  if(!requested)return;
  let cancelled=false;
  void listSessionEvidence(worldId).then(recent=>{
   if(cancelled)return;
   const refs=restored.current;
   const pinned=refs.map(ref=>recent.find(item=>item.run_id===ref.run_id&&item.review_revision===ref.review_revision)??{
    run_id:ref.run_id,review_revision:ref.review_revision,title:`Saved session · ${ref.run_id.slice(0,8)}`,ended_at:"",source_count:0,
    citation_url:`/play?${new URLSearchParams({world:worldId,run:ref.run_id,evidence_revision:String(ref.review_revision)})}`,
   });
   setItems([...pinned,...recent.filter(item=>!pinned.includes(item))]);
  }).catch(cause=>{
   if(!cancelled)setError(cause instanceof Error?cause.message:"Session evidence unavailable");
  }).finally(()=>{if(!cancelled)setLoading(false)});
  return ()=>{cancelled=true};
 },[requested,worldId]);

 async function choose(item:SessionEvidenceIndexItem,checked:boolean){const rest=selected.filter(ref=>ref.run_id!==item.run_id);if(!checked){persist(rest);return}const identity=`${item.run_id}:${item.review_revision}`;const requestEpoch=++selectionEpoch.current;setSelecting(identity);setError(null);try{const pinned=await readSessionEvidence(worldId,item.run_id,item.review_revision);if(selectionEpoch.current!==requestEpoch)return;if(pinned.run_id!==item.run_id||pinned.review_revision!==item.review_revision)throw new Error("Selected session evidence changed; select it again");persist([...rest,{run_id:pinned.run_id,review_revision:pinned.review_revision,sha256:pinned.sha256}])}catch(cause){if(selectionEpoch.current===requestEpoch)setError(cause instanceof Error?cause.message:"Session evidence unavailable")}finally{if(selectionEpoch.current===requestEpoch)setSelecting(null)}}
 function persist(next:SessionEvidenceRef[]){try{localStorage.setItem(key,JSON.stringify(next))}catch{setError("Session attachment selection could not be saved in this browser");return}setSelected(next);onChange(next)}
 function clear(){restored.current=[];selectionEpoch.current+=1;setSelecting(null);try{localStorage.removeItem(key)}catch{}setSelected([]);onChange([])}
 return <details className="ingestion-session-supplements" onToggle={event=>{if(event.currentTarget.open)setRequested(true)}}><summary>Supplemental session evidence{selected.length?` (${selected.length} selected)`:""}</summary>
 <p>Optionally attach scene notes and closing reflections to the next extraction. Choose the matching played session explicitly. Your external recap stays the source text; these remain separately attributed context.</p>
 {selected.length?<button type="button" disabled={disabled} onClick={clear}>Clear selected session evidence</button>:null}
 {loading?<p role="status">Loading ended sessions…</p>:null}{error?<p role="alert">{error}</p>:null}
 {!loading&&!error&&items.length===0?<p>No ended sessions have saved evidence in this World yet.</p>:null}
 {items.map(item=>{const checked=selected.some(ref=>ref.run_id===item.run_id&&ref.review_revision===item.review_revision);const identity=`${item.run_id}:${item.review_revision}`;return <div key={identity}><label><input type="checkbox" checked={checked} disabled={disabled||loading||selecting!==null||(!checked&&selected.length>=3&&!selected.some(ref=>ref.run_id===item.run_id))} onChange={event=>void choose(item,event.target.checked)}/>{item.title}{item.ended_at?` · ended ${new Date(item.ended_at).toLocaleString()} · revision ${item.review_revision} · ${item.source_count} sources`:` · previously selected · revision ${item.review_revision}`}{selecting===identity?" · Loading source…":""}</label> <a href={item.citation_url} target="_blank" rel="noreferrer">Read saved evidence</a></div>})}
 </details>
}
