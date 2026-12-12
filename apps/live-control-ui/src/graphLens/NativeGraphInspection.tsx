import './NativeGraphInspection.css';
import {sameInspectionPin,isCatalogForWorld} from '../api/nativeGraphInspection';
import {useEffect,useId,useMemo,useRef,useState} from 'react';
import {getNativeGraphCatalog,inspectNativeGraph} from '../api/liveApi';
import type {NativeGraphCatalog,NativeGraphEntity,InspectionPin} from '../api/nativeGraphInspection';
import {NativeGraphObjectDetails} from './NativeGraphObjectDetails';

function errorText(error: unknown) {
 if (error instanceof Error && 'code' in error && error.code === 'native_graph_provisioning_pending') {
  return 'This World’s Graph hasn’t been published yet. Try again after publication.';
 }
 return error instanceof Error ? error.message : 'Reviewed Graph inspection is unavailable.';
}

const INITIAL_OBJECT_LIMIT = 50;

const pendingPickerCatalogs = new Map<string, { request: Promise<NativeGraphCatalog>; controller: AbortController; readers: number }>();

function acquirePickerCatalog(worldId: string) {
 const scope = { managed_world_id: worldId, scope_mode: 'world' as const, campaign_id: null };
 let pending = pendingPickerCatalogs.get(worldId);
 if (!pending) {
  const controller = new AbortController();
  const request = getNativeGraphCatalog(scope, controller.signal).finally(() => {
   if (pendingPickerCatalogs.get(worldId)?.request === request) pendingPickerCatalogs.delete(worldId);
  });
  pending = { request, controller, readers: 0 };
  pendingPickerCatalogs.set(worldId, pending);
 }
 const entry = pending;
 entry.readers++;
 return { request: entry.request, release: () => {
  entry.readers--;
  if (entry.readers === 0 && pendingPickerCatalogs.get(worldId) === entry) {
   pendingPickerCatalogs.delete(worldId);
   entry.controller.abort();
  }
 }};
}

/** Native inspection and optional authored selection share the same catalogue. */
export function NativeGraphInspection({worldId,onChoose,disabled=false,selectionAction='Use as context',compactPicker=false,autoFocusSearch=false}:{worldId:string;onChoose?:(pin:InspectionPin,entityId:string,label:string)=>void | false;autoFocusSearch?:boolean;disabled?:boolean;selectionAction?:'Use as context'|'Insert link';compactPicker?:boolean}) {
 const queryId=useId();
 const queryInput=useRef<HTMLInputElement>(null);
 const [catalog,setCatalog]=useState<NativeGraphCatalog|null>(null);
 const [failure,setFailure]=useState<string|null>(null);
 const [refresh,setRefresh]=useState(0);
 const [query,setQuery]=useState('');
 const [showAll, setShowAll] = useState(false);
 const [selected,setSelected]=useState<string|null>(null);
 const [detail,setDetail]=useState<NativeGraphEntity|null>(null);
 const [detailFailure,setDetailFailure]=useState<string|null>(null);
 const generation=useRef(0);
 useEffect(()=>{
  const epoch=++generation.current,abort=new AbortController();
  setShowAll(false);
  setCatalog(null);setFailure(null);setSelected(null);setDetail(null);setDetailFailure(null);
  const shared = compactPicker ? acquirePickerCatalog(worldId) : null;
  (shared?.request ?? getNativeGraphCatalog({managed_world_id:worldId,scope_mode:'world',campaign_id:null},abort.signal))
   .then(packet=>{if(epoch===generation.current){if(!isCatalogForWorld(packet,worldId))throw new Error('The World changed; refresh this view.');setCatalog(packet);}})
   .catch(e=>{if(epoch===generation.current&&!abort.signal.aborted)setFailure(errorText(e));});
  return()=>{generation.current++;abort.abort();shared?.release();};
 },[worldId,refresh,compactPicker]);
 useEffect(()=>{
  setDetail(null);setDetailFailure(null);
  if(!catalog||!selected)return;
  let active=true;const abort=new AbortController();
  inspectNativeGraph(catalog.scope,{kind:'entity',entity_id:selected},abort.signal)
   .then(packet=>{if(active){if(packet.schema!=='dmb_native_graph_entity_v1'||!sameInspectionPin(packet.scope,catalog.scope))throw new Error('The selected view changed; refresh it.');setDetail(packet);}})
   .catch(e=>{if(active&&!abort.signal.aborted)setDetailFailure(errorText(e));});
  return()=>{active=false;abort.abort();};
 },[catalog,selected]);
 const { namesBySubject, labels, connections } = useMemo(() => {
  const namesBySubject=new Map<string,Set<string>>();
  let connections = 0;
  for(const a of catalog?.assertions??[]) {
   if (a.value.kind === 'entity_ref') connections++;
   if(a.predicate==='dnd5e:name'&&a.value.kind==='literal'&&typeof a.value.value==='string') {
    const names=namesBySubject.get(a.subject_entity_id)??new Set<string>();
    names.add(a.value.value);namesBySubject.set(a.subject_entity_id,names);
   }
  }
  const labels = new Map<string, string>();
  for (const {entity_id} of catalog?.catalogue.entities ?? []) {
   const names = namesBySubject.get(entity_id);
   labels.set(entity_id, names?.size ? [...names].sort().join(' / ') : entity_id);
  }
  return { namesBySubject, labels, connections };
 }, [catalog]);
 const search = (compactPicker ? query.trim() : query).toLocaleLowerCase();
 const entities = catalog?.catalogue.entities ?? [];
 const nodes = !search ? entities : entities.filter(n=>
  (labels.get(n.entity_id)??n.entity_id).toLocaleLowerCase().includes(search)
  || (compactPicker && n.entity_id.toLocaleLowerCase().includes(search)));
 if (compactPicker && onChoose) {
  const term = search;
  const limit = term ? 20 : 3;
  const rank = (label: string) => {
   const name = label.toLocaleLowerCase();
   return name === term ? 0 : name.startsWith(term) ? 1 : 2;
  };
  const results = nodes.map(node => {
   const id = node.entity_id;
   const label = labels.get(id) ?? id;
   const names = namesBySubject.get(id);
   return { id, label, rank: id.toLocaleLowerCase() === term ? 0 : names ? Math.min(...[...names].map(rank)) : rank(label) };
  }).sort((a,b) => a.rank - b.rank || Number(a.id === a.label) - Number(b.id === b.label) || a.label.localeCompare(b.label));
  const occurrences = new Map<string,number>();
  for (const {label} of results) occurrences.set(label, (occurrences.get(label) ?? 0) + 1);
  return <section className="native-graph-picker" aria-label="World objects">
   <label htmlFor={queryId}>Find an object</label>
   <input id={queryId} className="surface-context-select" type="search" ref={queryInput} autoFocus={autoFocusSearch} value={query} onChange={event=>setQuery(event.target.value)} />
   {failure ? <>
    <p role="alert">{failure}</p>
    <button type="button" className="surface-context-action" onClick={()=>setRefresh(value=>value+1)}>Retry</button>
   </> : !catalog ? <p role="status">Loading World objects…</p> : results.length ? (
    <ul>{results.slice(0,limit).map(result=><li key={result.id}>
     <button type="button" className="surface-context-action" disabled={disabled}
      aria-label={`Add ${result.label}${(occurrences.get(result.label) ?? 0) > 1 ? ` (${result.id})` : ""}`}
      onClick={()=>{if(!disabled && catalog.scope.managed_world_id === worldId) {
       if (onChoose(catalog.scope,result.id,result.label) !== false) queryInput.current?.focus();
      }}}>
      <span title={result.id === result.label ? result.id : undefined}>{result.id === result.label ? "Unnamed object" : result.label}
       {(result.id === result.label || (occurrences.get(result.label) ?? 0) > 1) && <small>{result.id}</small>}
      </span><span aria-hidden="true">+</span>
     </button>
    </li>)}</ul>
   ) : <p>{term ? "No matching objects." : "No objects in this World yet."}</p>}
   {catalog && !failure && results.length > limit && <p>Showing {limit} of {results.length}. Search to narrow results.</p>}
  </section>;
 }
 const visible = showAll ? nodes : nodes.slice(0, INITIAL_OBJECT_LIMIT);
 return <section className="native-graph-inspection" aria-label="Reviewed Graph inspection">
  <p role="note">{onChoose?(selectionAction==='Insert link'?'Insert a link to an existing object in this World.':'Select an object as context. Its sources are read when your request runs.'):'Read-only reviewed material. Question sources and publication are selected separately.'}</p>
  <button type="button" onClick={()=>{setCatalog(null);setDetail(null);setSelected(null);setRefresh(v=>v+1);}}>Refresh reviewed Graph</button>
  {failure?<p role="alert">{failure}</p>:!catalog?<p role="status">Loading reviewed Graph…</p>:<>
   <p role="status">{catalog.catalogue.entities.length} objects · {connections} connections · {catalog.catalogue.completeness.status==='complete'?'Complete for this view':'Partial view'}</p>
   <p>This describes the selected published revision, not the completeness of your sources.</p>
   <div className="native-graph-inspection__layout"><nav aria-label="Reviewed Graph objects">
    <label htmlFor={queryId}>Find an object</label><input id={queryId} type="search" autoFocus={Boolean(onChoose)} value={query} onChange={e=>{setQuery(e.target.value);setShowAll(false);}}/>
    {nodes.length > INITIAL_OBJECT_LIMIT && (
     <button type="button" aria-expanded={showAll} onClick={() => setShowAll(value => !value)}>
      <span aria-hidden="true">{showAll ? '▴' : '▾'}</span>{' '}
      {showAll ? `Show first ${INITIAL_OBJECT_LIMIT}` : `Show all ${nodes.length} objects`}
     </button>
    )}
    <ul>{visible.map(n=><li key={n.entity_id}><button type="button" aria-label={onChoose&&labels.get(n.entity_id)!==n.entity_id?`${labels.get(n.entity_id)} ${n.entity_id}`:labels.get(n.entity_id)} aria-current={selected===n.entity_id?'true':undefined}
     onClick={()=>{if(selected===n.entity_id)return;setDetail(null);setDetailFailure(null);setSelected(n.entity_id);}}>{labels.get(n.entity_id)}{onChoose&&<small>{n.entity_id}</small>}</button>{onChoose&&<button type="button" disabled={disabled} aria-label={selectionAction==='Insert link'?`Insert link to ${labels.get(n.entity_id)}`:`Use ${labels.get(n.entity_id)} as context`} onClick={()=>{if(!disabled&&catalog.scope.managed_world_id===worldId)onChoose(catalog.scope,n.entity_id,labels.get(n.entity_id)??n.entity_id);}}>{selectionAction}</button>}</li>)}</ul>
    {!nodes.length?<p>{catalog.catalogue.entities.length?'No matching objects.':'No reviewed objects are available in this view.'}</p>:null}
   </nav><article aria-label="Reviewed object details">
    {!selected?<p>Select an object to inspect its records and sources.</p>:detailFailure?<p role="alert">{detailFailure}</p>:!detail?<p role="status">Loading selected object…</p>:<>
     <NativeGraphObjectDetails detail={detail} entityId={selected} label={labels.get(selected)??selected} labels={labels}/>
    </>}
   </article></div>
   <details><summary>View details</summary><p>Revision: {catalog.scope.revision_id}</p><p>World: {catalog.scope.managed_world_id}</p></details>
  </>}
 </section>;
}
