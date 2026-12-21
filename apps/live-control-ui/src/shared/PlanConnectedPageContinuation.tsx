import { appRouteFromLocationSnapshot, getAppLocationSnapshot } from "../chrome/appNavigation";
import {useContext,useEffect,useId,useState} from 'react';
import {listWorkspaceDocuments} from '../api/liveApi';
import type {WorkspaceDocumentRecord} from '../api/types';
import type {ConnectedPageOperation} from '../api/connectedPageApi';
import {useOfferBuildDraft} from '../agentInteraction/conversationComposerDrafts';
import {WorldDockControls} from '../agentInteraction/WorldDockControls';
import {navigatePrimaryAppHref} from '../chrome/appNavigation';

/** Offer the remaining request for review only after confirmed creation. */
export function PlanConnectedPageContinuation({operation,worldId,ownerDocumentId,originalRequest}:{
 operation:ConnectedPageOperation;worldId:string;ownerDocumentId:string;originalRequest?:string;
}) {
 const offer=useOfferBuildDraft(worldId);
 const dock=useContext(WorldDockControls);
 const [error,setError]=useState(''),[documents,setDocuments]=useState<{world:string;records:WorkspaceDocumentRecord[]}|null>(null),[destination,setDestination]=useState(''),[retry,setRetry]=useState(0);
 const selectId=useId(),hasRequest=typeof originalRequest==='string'&&Boolean(originalRequest.trim());
 useEffect(()=>{
  let current=true;setDocuments(null);setDestination('');setError('');
  if(operation.phase!=='complete'||operation.intent.world_id!==worldId||operation.page?.world_id!==worldId||!hasRequest)return;
  listWorkspaceDocuments({world_id:worldId,kind:'worldbuilding_source',status:'active'}).then(list=>{
   if(current)setDocuments({world:worldId,records:list.records.filter(record=>record.world_id===worldId&&record.kind==='worldbuilding_source'&&record.status==='active'&&record.document_id!==operation.page!.document_id)});
  }).catch(()=>{if(current)setError('Build pages could not be loaded.');});
  return()=>{current=false;};
 },[worldId,operation.operation_id,operation.phase,operation.page?.document_id,operation.page?.world_id,operation.intent.world_id,hasRequest,retry]);
 if(operation.phase!=='complete'||!operation.page||operation.intent.world_id!==worldId
   ||operation.page.world_id!==worldId||!('kind' in operation.intent.origin)
   ||!hasRequest)return null;
 const pages=documents?.world===worldId?documents.records:[];
 const chosen=pages.find(page=>page.document_id===destination);
 const message=`The page “${operation.intent.title}” has been created. Keep it as a scaffold; do not recreate or develop it. Continue only the remaining requested edits on this selected page.

Original request:
${originalRequest}`;
 return <section aria-label="Continue page work">
  <p>Choose where to finish the remaining edits in Build. Review the request before sending.</p>
  <label htmlFor={selectId}>Continue work on</label><select id={selectId} value={destination} onChange={event=>setDestination(event.target.value)} disabled={!documents}><option value="">Choose an existing page</option>{pages.map(page=><option key={page.document_id} value={page.document_id}>{page.title}</option>)}</select>
  {error&&<p role="alert">{error}</p>}
  {error==='Build pages could not be loaded.'&&<button type="button" onClick={()=>setRetry(n=>n+1)}>Retry Build pages</button>}
  <button type="button" disabled={!chosen} onClick={()=>{
   const query=new URLSearchParams(window.location.search);
   if(appRouteFromLocationSnapshot(getAppLocationSnapshot())!=='plan'||query.get('world')!==worldId||query.get('documentId')!==ownerDocumentId){setError('The Adventure destination changed. Nothing was sent.');return;}
   if(!chosen)return;
   const issue=offer(chosen.document_id,message);
   if(issue){setError(issue);return;}
   dock?.setOpen(true);
   navigatePrimaryAppHref('/build?'+new URLSearchParams({world:worldId,documentId:chosen.document_id,campaign:worldId}));
  }}>Continue in Build</button>
 </section>;
}
