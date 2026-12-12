import {displayClassification} from "../nativeGraphDemo/nativeGraphPresentation";
import {GraphNodeViewer} from "./GraphNodeViewer";
import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {AuthoredGraphReferenceV1} from '../api/types';
import {sameInspectionPin,type InspectionPin,type NativeGraphEntity} from '../api/nativeGraphInspection';
import {inspectNativeGraph} from '../api/liveApi';
import {NodeDossier} from './NodeDossier';
import {buildNodeExplorer} from './nodeExplorerModel';
import { MatchingBuildPageLink } from './MatchingBuildPageLink';
import '../statblocks/SavedStatblockDialog.css';

type PreviewProps = {
 onClose: () => void;
 inlineHost?: HTMLElement;
} & (
 { reference: AuthoredGraphReferenceV1; pending?: never }
 | { reference?: null; pending: { label: string; error: string | null; retry: () => void } }
);

/** Open one modal for both pin resolution and the exact object read. */
export function NativeGraphObjectPreview({reference:ref,pending,onClose,inlineHost}:PreviewProps) {
 const dialog=useRef<HTMLDialogElement>(null);
 const [detail,setDetail]=useState<NativeGraphEntity|null>(null),[failure,setFailure]=useState<string|null>(null),[retry,setRetry]=useState(0);
 // Close while the dialog is connected so the browser can restore focus to its opener.
 useLayoutEffect(()=>{const node=dialog.current;node?.showModal();return()=>node?.close();},[]);
 useEffect(()=>{
  setDetail(null);setFailure(null);
  if(!ref)return;
  let active=true;const abort=new AbortController();
  const pin:InspectionPin={managed_world_id:ref.managed_world_id,native_world_id:ref.native_world_id,binding_version:ref.binding_version,revision_id:ref.graph_revision,scope_mode:'world',campaign_id:null};
  inspectNativeGraph(pin,{kind:'entity',entity_id:ref.node_id},abort.signal).then(packet=>{
   if(!active)return;
   if(packet.schema!=='dmb_native_graph_entity_v1'||!sameInspectionPin(packet.scope,pin))throw new Error('The object read did not match this reference.');
   setDetail(packet);
  }).catch(error=>{if(active&&!abort.signal.aborted)setFailure(error instanceof Error?error.message:'This object could not be opened.');});
  return()=>{active=false;abort.abort();};
 },[ref,retry]);
 const label=ref && ref.label!==ref.node_id ? ref.label : pending?.label ?? 'World object';
 const labels = new Map(ref ? [[ref.node_id, label]] : []);
 const dossier = ref && detail?.entity.found ? buildNodeExplorer(detail, ref.node_id, labels) : null;
 const kind = dossier && displayClassification(dossier.identityAssertions.flatMap(assertion =>
  assertion.predicate.endsWith(':classification') && assertion.value.kind === 'term_ref' ? [assertion.value.term] : []
 ));
 const error=pending?.error??failure;
 const retryRead=pending?.retry??(()=>setRetry(value=>value+1));
 return createPortal(<dialog ref={dialog} className="saved-statblock-dialog native-graph-object-preview" aria-label={ref?`Object · ${ref.label}`:"World Graph object"} onClose={event=>{if(!event.currentTarget.open)onClose();}} onKeyDown={event=>{if(event.key==='Escape')event.stopPropagation();}}>
  <div className="saved-statblock-dialog__body">
  <GraphNodeViewer dialog label={label} kind={kind || undefined} partial={detail?.entity.completeness.status === "partial"} controls={<button type="button" autoFocus aria-label={ref?"Close object preview":"Close object"} onClick={onClose}>×</button>}>
   {error?<><p role="alert">{error}</p><button type="button" onClick={retryRead}>{pending ? "Retry object" : "Retry object preview"}</button></>:!detail?<p role="status">{pending?"Opening object…":"Loading selected object…"}</p>:dossier && ref ? <>
    {ref.label !== ref.node_id && <MatchingBuildPageLink worldId={ref.managed_world_id} label={ref.label} onOpen={onClose} />}
    <NodeDossier model={dossier} detail={detail} entityId={ref.node_id} labels={labels}
      showStatblocks={kind !== "event"} inlineHost={inlineHost} onInlineOpened={onClose} eagerStatblocks compactPreview />
   </> : <p>This object is unavailable in the selected revision.</p>}
  </GraphNodeViewer>
  </div>
 </dialog>,document.body);
}
