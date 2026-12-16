import {createGraphObjectSearch} from '../worldGraph/graphObjectSearch';
import {useEffect,useId,useMemo,useRef,useState} from 'react';
import {getNativeSourceCatalog,readNativeSource} from '../api/liveApi';
import {sameInspectionPin} from '../api/nativeGraphInspection';
import {isNativeSourceSections,type NativeSourceSection} from '../api/nativeSourceInspection';
import type {AuthoredSourceReferenceV1} from '../api/types';
import type {AuthoredRecapPassage,NativeSourceCatalog,NativeSourceMetadata} from '../api/nativeSourceInspection';
import {WorldPlanAgentAnswer} from '../planSurface/components/WorldPlanAgentAnswer';

const identity=(s:NativeSourceMetadata)=>`${s.source_artifact.source_artifact_id}:${s.source_revision.source_revision_id}`;
function sourceKind(source: NativeSourceMetadata) {
 switch(source.origin?.namespace) {
  case 'dungeonbuddy.native_graph_explorer': return 'Graph edit';
  case 'dungeonbuddy.workspace-document-registry': return 'Page';
  case 'dungeonbuddy.app-recap-source.v1': return 'Recap';
  case 'dungeonbuddy.pdf-region': return 'PDF region';
  case 'dungeonbuddy.map-region.v1': return 'Map region';
  case 'dungeonbuddy.threat-draft': return 'Threat draft';
  default: return {recap:'Recap',worldbuilding:'Worldbuilding',other:'Other'}[source.navigation.kind];
 }
}
const failureText=(e:unknown)=>e instanceof Error?e.message:'Sources are unavailable.';

/** Human navigation and exact reads; filters never restrict agent evidence. */
export function NativeSourceInspection({worldId,onChoose,disabled=false,initialKind=""}:{worldId:string;onChoose?:(reference:AuthoredSourceReferenceV1)=>void;disabled?:boolean;initialKind?:""|"recap"}) {
 const id=useId(),generation=useRef(0);
 const [catalog,setCatalog]=useState<NativeSourceCatalog|null>(null),[failure,setFailure]=useState<string|null>(null);
 const [refresh,setRefresh]=useState(0),[query,setQuery]=useState(''),[kind,setKind]=useState<string>(initialKind),[campaign,setCampaign]=useState(''),[session,setSession]=useState('');
 const [readAttempt,setReadAttempt]=useState(0);
 const [sections,setSections]=useState<NativeSourceSection[]>([]),[passage,setPassage]=useState('');
 const [recapPassages,setRecapPassages]=useState<AuthoredRecapPassage[]>([]);
 const [selected,setSelected]=useState<NativeSourceMetadata|null>(null),[body,setBody]=useState<string|null>(null),[readFailure,setReadFailure]=useState<string|null>(null);
 const attachingRecap=Boolean(onChoose)&&selected?.source_artifact.source_classification==='dungeonbuddy.source:session_recap';
 useEffect(()=>{
  const epoch=++generation.current,abort=new AbortController();
  setCatalog(null);setFailure(null);setSelected(null);setBody(null);setReadFailure(null);
  setQuery('');setKind(initialKind);setCampaign('');setSession('');
  getNativeSourceCatalog({managed_world_id:worldId,scope_mode:'world',campaign_id:null},abort.signal)
   .then(packet=>{if(epoch!==generation.current)return;
    if(packet.schema!=='dmb_native_source_catalog_v1'||packet.scope.managed_world_id!==worldId||packet.scope.scope_mode!=='world'||packet.scope.campaign_id!==null||packet.catalogue.space_id!==packet.scope.native_world_id||packet.catalogue.revision_id!==packet.scope.revision_id)throw new Error('The World changed. Refresh sources.');
    if(!Array.isArray(packet.catalogue.sources)||packet.catalogue.sources.some(s=>!s.navigation))throw new Error('Source navigation metadata is unavailable. Refresh sources.');
    setCatalog(packet);
   }).catch(e=>{if(epoch===generation.current&&!abort.signal.aborted)setFailure(failureText(e));});
  return()=>{generation.current++;abort.abort();};
 },[worldId,refresh,initialKind]);
 const current=catalog?.scope.managed_world_id===worldId?catalog:null;
 useEffect(()=>{
  setBody(null);setReadFailure(null);setSections([]);setPassage('');setRecapPassages([]);
  if(!current||!selected)return;
  let active=true;const abort=new AbortController();
  const evidence=selected.evidence_ref_ids[0];
  if(!evidence){setReadFailure('This exact source has no available opening.');return;}
  readNativeSource(current.scope,{source_artifact_id:selected.source_artifact.source_artifact_id,source_revision_id:selected.source_revision.source_revision_id,evidence_ref_id:evidence,
   ...(attachingRecap?{include_recap_passages:true}:{})},abort.signal)
   .then(packet=>{if(!active)return;
    if(packet.schema!=='dmb_native_source_body_v1'||!sameInspectionPin(packet.scope,current.scope)||packet.source.status!=='available'||typeof packet.source.body_text!=='string'||packet.source.source_artifact_id!==selected.source_artifact.source_artifact_id||packet.source.source_revision_id!==selected.source_revision.source_revision_id||packet.source.body_sha256!==selected.source_revision.content_sha256||packet.source.evidence_ref_id!==evidence)throw new Error('The exact source is unavailable. Refresh sources and choose it again.');
    if(packet.section_catalog!==null&&!isNativeSourceSections(packet.section_catalog,packet.source.body_text))throw new Error('The exact source passages are unavailable. Refresh sources and choose it again.');
    if(attachingRecap)setRecapPassages(packet.authored_recap_passages??[]);
    setSections(packet.section_catalog?.sections??[]);setBody(packet.source.body_text);
   }).catch(e=>{if(active&&!abort.signal.aborted)setReadFailure(failureText(e));});
  return()=>{active=false;abort.abort();};
 },[current,selected,readAttempt,attachingRecap]);
 const characters=useMemo(()=>body===null?[]:Array.from(body),[body]);
 const selectedSection=sections.find(section=>section.section_id===passage);
 const passages=sections.filter(section=>section.char_start!==0||section.char_end!==characters.length);
 const selectedRecapPassage=recapPassages.find(section=>section.section_id===passage);
 const visibleBody=selectedRecapPassage&&body!==null
  ?new TextDecoder('utf-8',{ignoreBOM:true}).decode(new TextEncoder().encode(body).subarray(selectedRecapPassage.byte_start,selectedRecapPassage.byte_end))
  :selectedSection?characters.slice(selectedSection.char_start,selectedSection.char_end).join(''):body;
 const sources=useMemo(()=>current?.catalogue.sources??[],[current]);
 const campaigns=useMemo(()=>[...new Set(sources.flatMap(s=>s.navigation.campaign_id?[s.navigation.campaign_id]:[]))].sort(),[sources]);
 const sessions=useMemo(()=>[...new Set(sources.filter(s=>!campaign||s.navigation.campaign_id===campaign)
  .flatMap(s=>s.navigation.session_id?[s.navigation.session_id]:[]))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true})),[sources,campaign]);
 // Numbers identify rows only within this catalog, never a saved reference.
 const displayNames=useMemo(()=>new Map(sources.map((source,index)=>[
  source, source.navigation.label?.trim() || `Source ${index+1} · ${sourceKind(source)}`,
 ])),[sources]);
 const searchSources=useMemo(()=>createGraphObjectSearch(sources,s=>({
  names: [], // Preserve source catalog order, including exact label matches.
  text: [displayNames.get(s),s.navigation.campaign_id??'',s.navigation.session_id??'',s.source_artifact.source_artifact_id].join(' ') + (s.navigation.label?.trim()?'':' Unnamed source'),
 })),[sources,displayNames]);
 const matches=useMemo(()=>searchSources(query),[searchSources,query]);
 const found=useMemo(()=>!kind&&!campaign&&!session?matches:matches.filter(({navigation})=>
  (!kind||navigation.kind===kind)&&(!campaign||navigation.campaign_id===campaign)&&(!session||navigation.session_id===session)
 ),[matches,kind,campaign,session]);
 return <section aria-label="Source browser">
  <button type="button" onClick={()=>{setCatalog(null);setSelected(null);setBody(null);setSections([]);setPassage('');setRefresh(v=>v+1);}}>Refresh sources</button>
  {failure?<p role="alert">{failure}</p>:!current?<p role="status">Loading sources…</p>:<>
   <p role="status">{sources.length} admitted sources · {current.catalogue.complete?'Complete source view':'Partial source view'}</p>
   {!current.navigation_complete&&<p role="status">Some source names or filters are unavailable. Sources without titles use their list number and type. Some filtered results may omit them.</p>}
   <div className="native-source-inspection__filters">
    <label htmlFor={`${id}-query`}>Find a source<input id={`${id}-query`} type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label>
    <label htmlFor={`${id}-type`}>Type<select id={`${id}-type`} value={kind} onChange={e=>setKind(e.target.value)}><option value="">All sources</option><option value="recap">Recaps</option><option value="worldbuilding">Worldbuilding</option><option value="other">Other</option></select></label>
    <label htmlFor={`${id}-campaign`}>Campaign<select id={`${id}-campaign`} value={campaign} onChange={e=>{setCampaign(e.target.value);setSession('');}}><option value="">All campaigns</option>{campaigns.map(c=><option key={c}>{c}</option>)}</select></label>
    <label htmlFor={`${id}-session`}>Session<select id={`${id}-session`} value={session} onChange={e=>setSession(e.target.value)}><option value="">All sessions</option>{sessions.map(s=><option key={s}>{s}</option>)}</select></label>
   </div>
   <p>{found.length} matching sources</p>
   <div className="loaded-graph-explorer__layout"><nav aria-label="Available sources"><ul>{found.map(s=><li key={identity(s)}><button type="button" aria-current={selected&&identity(selected)===identity(s)?'true':undefined} onClick={()=>{setBody(null);setReadFailure(null);setSections([]);setPassage('');setSelected(s);setReadAttempt(v=>v+1);}}>{displayNames.get(s)}<small>{[s.navigation.campaign_id,s.navigation.session_id].filter(Boolean).join(' · ')}</small></button></li>)}</ul>{!found.length&&<p>{sources.length?'No sources match these filters.':'No admitted sources are available in this view.'}</p>}</nav>
    <article aria-label="Selected source">
     {!selected?<p>Choose a source to read its saved text.</p>:<><h3>{displayNames.get(selected)}</h3>
      {selected.navigation.origin_matches_current_metadata===false&&<p>Current page name; the text below is the selected saved source version.</p>}
      {readFailure?<p role="alert">{readFailure}</p>:body===null?<p role="status">Opening exact source…</p>:<>
       <label htmlFor={`${id}-passage`}>Read passage<select id={`${id}-passage`} value={passage} onChange={e=>setPassage(e.target.value)}><option value="">Whole source</option>{attachingRecap
        ?recapPassages.map((section,index)=><option key={section.section_id} value={section.section_id}>Published passage {index+1}</option>)
        :passages.map(section=><option key={section.section_id} value={section.section_id}>{section.label} · lines {section.line_start}–{section.line_end}</option>)}</select></label>
       {selectedSection&&<p role="status">Lines {selectedSection.line_start}–{selectedSection.line_end} of this saved source.</p>}
       {!(attachingRecap?recapPassages:passages).length&&<p>{attachingRecap?'This recap has no published passages to include.':'This source has no smaller sections.'}</p>}
       {onChoose&&(!attachingRecap||selectedRecapPassage)&&<button type="button" disabled={disabled} onClick={()=>onChoose({schema:'dmb_authored_source_reference_v1',managed_world_id:worldId,native_world_id:current.scope.native_world_id,binding_version:current.scope.binding_version,knowledge_revision:current.scope.revision_id,source_artifact_id:selected.source_artifact.source_artifact_id,source_revision_id:selected.source_revision.source_revision_id,evidence_ref_id:selectedRecapPassage?.evidence_ref_id??selected.evidence_ref_ids[0],content_sha256:selected.source_revision.content_sha256,selection_kind:selectedRecapPassage||selectedSection?'section':'full_document',section_id:selectedRecapPassage?.section_id??selectedSection?.section_id??null,label:selected.navigation.label?.trim()||'Unnamed source'})}>{selectedRecapPassage||selectedSection?'Include passage':'Include source'}</button>}
       <WorldPlanAgentAnswer answer={visibleBody!}/>
      </>}
      <details><summary>Source version</summary><p>{selected.source_artifact.source_artifact_id}</p><p>{selected.source_revision.source_revision_id}</p><p>Body SHA-256: {selected.source_revision.content_sha256}</p><p>Knowledge revision: {current.scope.revision_id}</p>{selectedSection&&<><p>Passage selector: markdown_sections_v1</p><p>Section: {selectedSection.section_id}</p><p>Lines: {selectedSection.line_start}–{selectedSection.line_end}</p></>}</details>
     </>}
    </article>
   </div>
  </>}
 </section>;
}
