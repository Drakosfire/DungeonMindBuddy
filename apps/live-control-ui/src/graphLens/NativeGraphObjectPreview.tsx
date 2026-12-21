import {displayClassification} from "../nativeGraphDemo/nativeGraphPresentation";
import {GraphNodeViewer} from "./GraphNodeViewer";
import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {AuthoredGraphReferenceV1} from '../api/types';
import {sameInspectionPin,type InspectionPin,type NativeGraphEntity} from '../api/nativeGraphInspection';
import { readCurrentNativeObjectReference } from './readCurrentNativeObjectReference';
import {inspectNativeGraph} from '../api/liveApi';
import {NodeDossier} from './NodeDossier';
import {buildNodeExplorer} from './nodeExplorerModel';
import { MatchingBuildPageLink } from './MatchingBuildPageLink';
import '../statblocks/SavedStatblockDialog.css';

type PreviewProps = {
 onClose: () => void;
 inlineHost?: HTMLElement;
} & (
 { reference: AuthoredGraphReferenceV1; current?: never }
 | { reference?: never; current: { worldId: string; nodeId: string; label: string } }
);

class ReferenceMismatch extends Error {}

async function readPinned(ref: AuthoredGraphReferenceV1, signal: AbortSignal) {
 const pin:InspectionPin={managed_world_id:ref.managed_world_id,native_world_id:ref.native_world_id,binding_version:ref.binding_version,revision_id:ref.graph_revision,scope_mode:'world',campaign_id:null};
 const detail = await inspectNativeGraph(pin, {kind:'entity',entity_id:ref.node_id}, signal);
 if (detail.schema !== 'dmb_native_graph_entity_v1' || !sameInspectionPin(detail.scope, pin))
   throw new ReferenceMismatch('The object read did not match this reference.');
 return { reference: ref, detail };
}

/** One modal and one cancellable read for both current links and captured pins. */
export function NativeGraphObjectPreview({reference,current,onClose,inlineHost}:PreviewProps) {
 const dialog=useRef<HTMLDialogElement>(null);
 const [result,setResult]=useState<{reference: AuthoredGraphReferenceV1; detail: NativeGraphEntity} | null>(null);
 const [error,setError]=useState<string|null>(null),[retry,setRetry]=useState(0);
 // Close while the dialog is connected so the browser can restore focus to its opener.
 useLayoutEffect(()=>{const node=dialog.current;node?.showModal();return()=>node?.close();},[]);
 useEffect(()=>{
  setResult(null);
  setError(null);
  const abort = new AbortController();
  const read = reference ? readPinned(reference, abort.signal)
    : readCurrentNativeObjectReference(current.worldId, current.nodeId, abort.signal);
  read.then(value => {
   if (!abort.signal.aborted) setResult(value);
  }).catch(cause => {
   if (abort.signal.aborted) return;
   if (cause instanceof ReferenceMismatch) setError(cause.message);
   else if (cause?.code === 'native_inspection_entity_unavailable') {
     setError(reference ? 'This object is unavailable in the selected revision.'
       : 'This object is unavailable in the current reviewed Graph.');
   } else {
     setError(reference ? 'Buddy couldn’t open this version of the object.'
       : cause instanceof Error ? cause.message : 'This object could not be opened.');
   }
  });
  return () => abort.abort();
 },[reference,current?.worldId,current?.nodeId,retry]);
 const ref = reference ?? result?.reference;
 const detail = result?.detail;
 const label = ref ? (ref.label !== ref.node_id ? ref.label : 'World object') : current?.label || 'World object';
 const labels = new Map(ref ? [[ref.node_id, label]] : []);
 const dossier = ref && detail?.entity.found ? buildNodeExplorer(detail, ref.node_id, labels) : null;
 const kind = dossier && displayClassification(dossier.identityAssertions.flatMap(assertion =>
  assertion.predicate.endsWith(':classification') && assertion.value.kind === 'term_ref' ? [assertion.value.term] : []
 ));
 return createPortal(<dialog ref={dialog} className="saved-statblock-dialog native-graph-object-preview" aria-label={ref?`Object · ${ref.label}`:"World Graph object"} onClose={event=>{if(!event.currentTarget.open)onClose();}} onKeyDown={event=>{if(event.key==='Escape')event.stopPropagation();}}>
  <div className="saved-statblock-dialog__body">
  <GraphNodeViewer dialog label={label} kind={kind || undefined} partial={detail?.entity.completeness.status === "partial"} controls={<button type="button" autoFocus aria-label={ref?"Close object preview":"Close object"} onClick={onClose}>×</button>}>
   {error?<><p role="alert">{error}</p><button type="button" onClick={()=>setRetry(value=>value+1)}>{current ? "Retry object" : "Retry object preview"}</button></>:!detail?<p role="status">{current?"Opening object…":"Loading selected object…"}</p>:dossier && ref ? <>
    {ref.label !== ref.node_id && <MatchingBuildPageLink worldId={ref.managed_world_id} label={ref.label} onOpen={onClose} />}
    <NodeDossier model={dossier} detail={detail} entityId={ref.node_id} labels={labels}
      showStatblocks={kind !== "event"} inlineHost={inlineHost} onInlineOpened={onClose} compactPreview />
   </> : <p>This object is unavailable in the selected revision.</p>}
  </GraphNodeViewer>
  </div>
 </dialog>,document.body);
}
