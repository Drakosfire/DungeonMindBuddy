import {PlanConnectedPageContinuation} from './PlanConnectedPageContinuation';
import type {BuildWorkspaceDocumentController} from '../buildSurface/useBuildWorkspaceDocumentController';
import {BuildRelationshipReview} from '../buildSurface/BuildRelationshipReview';
import type {RelationshipSeed} from '../buildSurface/buildRelationshipRecovery';
import {useEffect,useId,useLayoutEffect,useMemo,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {MarkdownCanvasSessionValue} from '../markdownCanvas/markdownCanvasTypes';
import {useOptionalAgentInteraction} from '../agentInteraction/AgentInteractionProvider';
import {SurfaceSelectionActions,captureSurfaceTextSelection,selectedPassage} from '../surfaceInteraction/SurfaceSelectionActions';
import {prepareConnectedPage,confirmConnectedPage,recoverConnectedPage,readConnectedPageForPage,validConnectedPageIntent,type ConnectedPageIntent,type ConnectedPageOperation} from '../api/connectedPageApi';
import {getNativeNamedClasses} from '../api/liveApi';
import {connectedPageIdentities,type ConnectedPageIdentity} from '../buildSurface/nativeConnectedPageIdentities';
import {readConnectedPageRecovery,retainConnectedPageRequest,clearConnectedPageRequest,queueConnectedPageBuildOut} from '../buildSurface/connectedPageAuthoring';
import {publishConnectedPageReviewHost,type ConnectedPageReviewSeed} from './connectedPageReviewHost';
import {canonical,isCollaboration} from '../shared/sourcePassageProtocol';
import './ConnectedPageReviewControl.css';
const errorText=(reason:unknown)=>reason instanceof Error?reason.message:'The page request could not finish.';
type Props={surface:'build';session:MarkdownCanvasSessionValue|null;relationshipsHost?:HTMLElement|null;selectDocument:BuildWorkspaceDocumentController['selectDocument'];refreshDocuments:()=>unknown}
  |{surface:'plan';worldId:string;documentId:string};
export function ConnectedPageReviewControl(props:Props){
  const locationHelpId=useId();
  const session=props.surface==='build'?props.session:null,agent=useOptionalAgentInteraction();
  const relationshipsHost=props.surface==='build'?props.relationshipsHost??null:null;
  const current=useRef(session);current.current=session;
  const dialog=useRef<HTMLDialogElement>(null),busyRef=useRef<number|null>(null),mounted=useRef(true);
  const [relationshipSeed,setRelationshipSeed]=useState<RelationshipSeed|null>(null);
  const [open,setOpen]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [origin,setOrigin]=useState<ConnectedPageIntent['origin']|null>(null),[retained,setRetained]=useState<ConnectedPageIntent|null>(null);
  const [operation,setOperation]=useState<ConnectedPageOperation|null>(null),[pageOperation,setPageOperation]=useState<ConnectedPageOperation|null>(null);
  const [title,setTitle]=useState(''),[personLabel,setPersonLabel]=useState(''),[personChoice,setPersonChoice]=useState('');
  const [placeChoice,setPlaceChoice]=useState(''),[relationships,setRelationships]=useState<('owns'|'operates')[]>([]);
  const [mode,setMode]=useState<'scaffold'|'build_out'>('scaffold'),[instructions,setInstructions]=useState('');
  const [reviewSeed,setReviewSeed]=useState<ConnectedPageReviewSeed|null>(null);
  const [reviewDraftError,setReviewDraftError]=useState('');
  const [nodes,setNodes]=useState<ConnectedPageIdentity[]|null>(null);
  const [lookupError,setLookupError]=useState('');
  const identitiesChecked=nodes!==null;
  const loading=open&&!retained&&!identitiesChecked&&!lookupError;
  const world=props.surface==='plan'?props.worldId:session?.record?.world_id,documentId=props.surface==='plan'?props.documentId:session?.record?.document_id;
  const scope=useRef({world,documentId,epoch:0});
  if(scope.current.world!==world||scope.current.documentId!==documentId)scope.current={world,documentId,epoch:scope.current.epoch+1};
  const openReviewRef=useRef<(seed:ConnectedPageReviewSeed)=>void>(()=>{});
  openReviewRef.current=seed=>{if(!world||!documentId||seed.worldId!==world||seed.ownerDocumentId!==documentId||busyRef.current!==null)throw new Error('The page review destination changed.');
    if(reviewDraftError)throw new Error(reviewDraftError);
    if(reviewSeed){if(reviewSeed.sourceTurnId===seed.sourceTurnId&&JSON.stringify(reviewSeed.proposal)===JSON.stringify(seed.proposal)){setOpen(true);return;}throw new Error('Resolve the existing page review before opening another.');}
    if(readConnectedPageRecovery(world,documentId))throw new Error('Resolve the retained page creation before opening another review.');
    setReviewSeed(seed);setOrigin(seed.origin);setTitle(seed.proposal.title);setPersonLabel(seed.proposal.person_label??'');setPersonChoice('');setPlaceChoice('');setRelationships(seed.proposal.relationships);setInstructions(seed.proposal.instructions);setMode('scaffold');setError('');setOpen(true);};
  useLayoutEffect(()=>{if(!world||!documentId)return;return publishConnectedPageReviewHost({worldId:world,documentId,open:seed=>openReviewRef.current(seed)});},[world,documentId]);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;scope.current.epoch+=1;};},[]);
  const captureScope=()=>{const epoch=scope.current.epoch;return()=>mounted.current&&scope.current.epoch===epoch;};
  useEffect(()=>{if(open&&dialog.current&&!dialog.current.open)dialog.current.showModal();},[open]);
  useEffect(()=>{
    let active=true;busyRef.current=null;setBusy(false);setOpen(false);setOrigin(null);setRetained(null);setOperation(null);setPageOperation(null);setError('');setReviewSeed(null);setReviewDraftError('');
    if(!world||!documentId)return;
    try{
      const saved=readConnectedPageRecovery(world,documentId);
      if(saved){if(props.surface==='plan'&&(saved.mode!=='scaffold'||!('kind' in saved.origin)))throw new Error('This retained creation is not a Plan scaffold review. Its request was kept.');setRetained(saved);void recoverConnectedPage(saved).then(result=>{if(active)setOperation(result);}).catch(()=>{/* Unknown outcomes retain the exact request; absence is not cancellation. */});}
      {const raw=sessionStorage.getItem('dmb:connected-page-review-draft:v1:'+JSON.stringify([world,documentId]));
        if(raw!==null){const v=JSON.parse(raw),seed=v.seed,f=v.fields;
          if(!['dmb_connected_page_review_draft_v1','dmb_connected_page_review_draft_v2'].includes(v.schema)||seed?.worldId!==world||seed?.ownerDocumentId!==documentId||!isCollaboration(seed?.proposal,true)||seed.proposal.kind!=='connected_page'||!f||!validConnectedPageIntent({operation_id:'11111111-1111-4111-8111-111111111111',world_id:world,title:f.title,origin:seed.origin,place:{node_id:null,label:f.title,kind:'location'},person:null,relationships:[],mode:f.mode,instructions:f.instructions})||typeof f.personLabel!=='string'||typeof f.personChoice!=='string'||typeof f.placeChoice!=='string'||!Array.isArray(f.relationships)||f.relationships.some((x:unknown)=>!['owns','operates'].includes(String(x))))throw new Error('The local page review could not be restored; its bytes were kept.');
          if(props.surface==='plan'&&f.mode!=='scaffold')throw new Error('This retained review requests an unavailable Plan action. Its bytes were kept.');
          if(saved&&canonical(seed.origin)!==canonical(saved.origin))throw new Error('The retained review origin changed; its request was kept.');
          setReviewSeed(seed);setOrigin(seed.origin);setTitle(f.title);setPersonLabel(f.personLabel);setPersonChoice(v.schema==='dmb_connected_page_review_draft_v2'?f.personChoice:'');setPlaceChoice(v.schema==='dmb_connected_page_review_draft_v2'?f.placeChoice:'');setRelationships(f.relationships);setInstructions(f.instructions);setMode(f.mode);
        }}
    }catch(reason){setError(errorText(reason));setReviewDraftError(errorText(reason));}
    return()=>{active=false;};
  },[world,documentId]);
  useEffect(()=>{
    if(!reviewSeed||!world||!documentId||reviewSeed.worldId!==world||reviewSeed.ownerDocumentId!==documentId||retained||reviewDraftError)return;
    try{const key='dmb:connected-page-review-draft:v1:'+JSON.stringify([world,documentId]),bytes=JSON.stringify({schema:'dmb_connected_page_review_draft_v2',seed:reviewSeed,fields:{title,personLabel,personChoice,placeChoice,relationships,mode,instructions}});sessionStorage.setItem(key,bytes);if(sessionStorage.getItem(key)!==bytes)throw new Error('Local page review could not be retained.');}
    catch(reason){setReviewDraftError(errorText(reason));setError(errorText(reason));}
  },[reviewSeed,world,documentId,title,personLabel,personChoice,placeChoice,relationships,mode,instructions,retained,reviewDraftError]);
  // A page carries the immutable operation ID. Its origin and acknowledged
  // connections remain inspectable after reload, without replaying a write.
  useEffect(()=>{
    let active=true;
    const id=session?.record?.connected_page_operation_id;
    if(!id||!world||!documentId)return;
    // The operation's full exact intent is recovered by its source tab request
    // for retries. A scoped read for the newly-created page is resolved below.
    void readConnectedPageForPage(id,world,documentId).then(result=>{
      if(active)setPageOperation(result);
    }).catch(reason=>{if(active)setError(errorText(reason));});
    return()=>{active=false;};
  },[world,documentId,session?.record?.connected_page_operation_id]);
  useEffect(()=>{
    setNodes(null);
    setLookupError('');
    if(!open||retained||!world||!documentId||!origin)return;
    const controller=new AbortController();
    const {signal}=controller;
    void getNativeNamedClasses(world,signal).then(graph=>{
      if(!signal.aborted)setNodes(connectedPageIdentities(graph,world));
    }).catch(reason=>{if(!signal.aborted)setLookupError(errorText(reason));});
    return ()=>controller.abort();
  },[open,retained,world,documentId,origin]);
  async function start(){
    const before=current.current,editor=before?.editor;
    if(!before?.record?.world_id||!before.snapshot||!editor||before.activeCommand)return;
    if(retained){setOrigin(retained.origin);setOpen(true);return;}
    if(reviewDraftError){setError(reviewDraftError);return;}
    if(reviewSeed){setOpen(true);return;}
    try{
      const capture=await captureSurfaceTextSelection(editor,()=>current.current?.editor===editor
        &&current.current?.record?.document_id===before.record!.document_id
        &&current.current?.snapshot?.loaded_revision===before.snapshot!.loaded_revision);
      const name=capture.selected_text.trim().replace(/:\s*$/,'');
      setOrigin({...capture,document_id:before.record.document_id,revision:before.snapshot.loaded_revision,content_sha256:before.snapshot.content_sha256});
      setTitle(name);setPersonLabel(name.match(/^([^’']+)[’']s\b/)?.[1]??'');setPersonChoice('');setPlaceChoice('');
      setRelationships([]);setInstructions('');setMode('scaffold');setError('');setOpen(true);
    }catch(reason){setError(errorText(reason));}
  }
  const people=useMemo(()=>{
    if(retained)return retained.person?.node_id ? [{nodeId:retained.person.node_id,label:retained.person.label}] : [];
    const query=personLabel.trim().toLowerCase();
    return personLabel ? nodes?.filter(n=>n.kind==='npc'&&n.names.some(name=>name.toLowerCase().includes(query)))??[] : [];
  },[retained,nodes,personLabel]);
  const places=useMemo(()=>{
    if(retained)return retained.place.node_id ? [{nodeId:retained.place.node_id,label:retained.place.label}] : [];
    const query=title.trim().toLowerCase();
    return nodes?.filter(n=>n.kind==='location'&&n.names.some(name=>name.toLowerCase().includes(query)))??[];
  },[retained,nodes,title]);
  // Persist only deliberate choices. Recompute a default against the latest lookup.
  const locationChoice=placeChoice||(identitiesChecked&&title.trim()&&!places.length?'__new__':'');
  async function openCreated(result:ConnectedPageOperation,buildOut:boolean,isCurrent=captureScope()){
    if(!isCurrent())return;
    if(!result.page)throw new Error("The created page is not available yet.");
    if(props.surface!=='build')return;
    props.refreshDocuments();
    const initial=result.initial_source;
    if(buildOut&&!initial)throw new Error('The exact initial page is unavailable; open the created page to continue.');
    const applied=await props.selectDocument(result.page.document_id,isCurrent,buildOut?{
      worldId:result.intent.world_id,revision:initial!.revision,digest:initial!.contentSha256,
    }:undefined);
    if(!applied)throw new Error("The page was created. Open it again to continue.");
    const finishLocal=()=>{
      const pending=readConnectedPageRecovery(result.intent.world_id,documentId!);
      if(pending?.operation_id!==result.operation_id)return;
      // Remove the draft first: a cleanup failure must leave the exact pending
      // request in place rather than reveal an old draft as a fresh creation.
      sessionStorage.removeItem('dmb:connected-page-review-draft:v1:'+JSON.stringify([result.intent.world_id,documentId]));
      clearConnectedPageRequest(pending,documentId!);
    };
    // Intentional activation replaces this component. The controller's scoped
    // success, then the queue/compose owners, govern the destination now.
    if(buildOut){queueConnectedPageBuildOut(result,finishLocal);agent?.setPaneOpen(true);}
    else if(result.phase==='complete')finishLocal();
  }

  async function create(){
    if(busyRef.current!==null||!world||!documentId||!origin||reviewDraftError||(!retained&&!identitiesChecked))return;
    const isCurrent=captureScope();
    const epoch=scope.current.epoch;busyRef.current=epoch;setBusy(true);setError('');
    try{
      let request=retained;
      if(!request){
        if(props.surface==='build'&&current.current?.record?.document_id!==documentId||!('kind' in origin)&&(props.surface!=='build'||JSON.stringify(current.current?.editor?.getJSON())!==origin.editor_json))
          throw new Error('The source changed. Close this form and select the passage again.');
        const person=relationships.length?(personChoice==='__new__'?{label:personLabel.trim(),kind:'npc' as const}
          :people.find(n=>n.nodeId===personChoice)):null;
        if(relationships.length&&!person)throw new Error('Choose the existing person or explicitly create a new one.');
        const place=locationChoice==='__new__'?{label:title.trim(),kind:'location' as const}:places.find(n=>n.nodeId===locationChoice);
        if(!place)throw new Error('Choose the location identity.');
        request={operation_id:crypto.randomUUID(),world_id:world,title:title.trim(),origin,
          place:{label:place.label,kind:'location',node_id:'nodeId'in place?place.nodeId:null},
          person:person?{label:person.label,kind:'npc',node_id:'nodeId'in person?person.nodeId:null}:null,
          relationships,mode,instructions};
        retainConnectedPageRequest(request,documentId);setRetained(request);
      }
      let result=await prepareConnectedPage(request);
      if(!isCurrent())return;
      setOperation(result);
      if(result.phase==='prepared')result=await confirmConnectedPage(result);
      if(!isCurrent())return;
      if(result.phase!=='complete')throw new Error('The created page is retained; its connections have not finished.');
      if(mounted.current)setOperation(result);
      if(props.surface==='build'){
        await openCreated(result,request.mode==='build_out',isCurrent);
        if(isCurrent()){setOpen(false);setRetained(null);}
      }
    }catch(reason){
      if(!isCurrent())return;
      setError(errorText(reason));
      try{
        const saved=readConnectedPageRecovery(world,documentId);
        if(saved){const recovered=await recoverConnectedPage(saved);if(isCurrent())setOperation(recovered);}
      }catch{/* Absence does not fence a concurrent reservation; retain the exact request. */}
    }finally{if(busyRef.current===epoch)busyRef.current=null;if(isCurrent())setBusy(false);}
  }
  function startRelationship(){
    const before=current.current,editor=before?.editor;
    if(!before?.record?.world_id||!before.snapshot||!editor||before.dirty||before.activeCommand){setError('Save the page before reviewing a relationship.');return;}
    try{const quote=selectedPassage(editor);
      setRelationshipSeed({document_source:{documentId:before.record.document_id,revision:before.snapshot.loaded_revision,contentSha256:before.snapshot.content_sha256},quote});
    }catch(reason){setError(errorText(reason));}
  }
  function finishPlanReview(){
    if(props.surface!=='plan'||operation?.phase!=='complete'||!retained||operation.operation_id!==retained.operation_id)return;
    const pending=readConnectedPageRecovery(world!,documentId!);
    if(pending?.operation_id!==retained.operation_id){setError('The retained creation changed. Reopen it before continuing.');return;}
    try{
      sessionStorage.removeItem('dmb:connected-page-review-draft:v1:'+JSON.stringify([world,documentId]));
      clearConnectedPageRequest(pending,documentId!);
      setRetained(null);setOperation(null);setReviewSeed(null);setOrigin(null);setOpen(false);setError('');
    }catch(reason){setError(errorText(reason));}
  }
  const createdPageAction=(result:ConnectedPageOperation)=>props.surface==='plan'
    ?<a href={'/build?'+new URLSearchParams({world:result.intent.world_id,documentId:result.page!.document_id,campaign:result.intent.world_id})} target="_blank" rel="noopener noreferrer">Open created page</a>
    :<button type="button" onClick={()=>void openCreated(result,false)}>Open created page</button>;
  if(!world||!documentId||props.surface==='build'&&!session?.editor)return null;
  const frozen=!!retained;
  const displayed=retained;
  return <>
    {props.surface==='build'&&<BuildRelationshipReview key={JSON.stringify([world,documentId])} worldId={world} documentId={documentId} seed={relationshipSeed} onConsumed={()=>setRelationshipSeed(null)}/>}
    {props.surface==='build'&&session?.editor&&<SurfaceSelectionActions editor={session.editor} actions={open?[]:[{id:'new-page',label:'＋ New page',invoke:()=>{void start();}},{id:'relationship',label:'Relationship',invoke:startRelationship}]}/>}
    {!open&&reviewSeed&&!retained&&<aside className="connected-page-recovery"><button type="button" onClick={()=>setOpen(true)}>Resume page review</button></aside>}
    {!open&&retained&&<aside className="connected-page-recovery"><button type="button" onClick={()=>{setOrigin(retained.origin);setOpen(true);}}>Resume page creation</button>
      {operation?.page&&createdPageAction(operation)}</aside>}
    {!open&&error&&<p role="alert">{error}</p>}
    {pageOperation&&relationshipsHost&&createPortal(<details className="connected-page-connections"><summary>{pageOperation.phase==='complete'?'Relationships & origin':'Connections pending'}</summary>
      <a href={'/build?'+new URLSearchParams({world,documentId:pageOperation.intent.origin.document_id,campaign:world})}>Original passage</a>
      {pageOperation.intent.relationships.map(predicate=><p key={predicate}>{pageOperation.intent.person?.label} → {predicate} → {pageOperation.intent.place.label}</p>)}
    </details>,relationshipsHost)}
    {open&&createPortal(<dialog ref={dialog} className="connected-page-dialog" aria-label="New page from selection" onCancel={()=>setOpen(false)} onClose={()=>setOpen(false)}>
      <header><h2>New page</h2><button type="button" aria-label="Close new page" onClick={()=>setOpen(false)}>×</button></header>
      <blockquote>{displayed?.origin.selected_text??origin?.selected_text}</blockquote>
      <form onSubmit={event=>{event.preventDefault();void create();}}>
        <fieldset disabled={busy||frozen}>
          <label>Page title <span aria-hidden="true">*</span><input aria-label="Page title" value={displayed?.title??title} onChange={event=>{setTitle(event.target.value);setPlaceChoice('');}} required maxLength={200}/></label>
          <label>Location <span aria-hidden="true">*</span><select required aria-label="Location" aria-describedby={locationHelpId} value={displayed?.place.node_id??(displayed?'__new__':locationChoice)} onChange={event=>setPlaceChoice(event.target.value)}>
            <option value="">Choose a location identity</option><option value="__new__">New location: {displayed?.place.label??title}</option>{places.map(n=><option key={n.nodeId} value={n.nodeId}>Existing: {n.label} ({n.nodeId})</option>)}
          </select></label>
          <p id={locationHelpId}>Create a new Graph location for this page, or link it to an existing location.</p>
          <label>Related person (optional)<input value={displayed?.person?.label??personLabel} onChange={event=>{setPersonLabel(event.target.value);setPersonChoice('');}} placeholder="Who owns or runs this place?"/></label>
          {(personLabel||displayed?.person)&&<><label>Person identity<select value={displayed?.person?.node_id??(displayed?.person?'__new__':personChoice)} onChange={event=>setPersonChoice(event.target.value)}>
            <option value="">Choose a person</option>{people.map(n=><option key={n.nodeId} value={n.nodeId}>Existing: {n.label} ({n.nodeId})</option>)}
            <option value="__new__">New person: {personLabel}</option></select></label>
            <div className="connected-page-relationships">{(['owns','operates'] as const).map(predicate=><label key={predicate}><input type="checkbox" checked={(displayed?.relationships??relationships).includes(predicate)}
              onChange={event=>setRelationships(before=>event.target.checked?[...before,predicate]:before.filter(p=>p!==predicate))}/>{displayed?.person?.label??personLabel} {predicate} {displayed?.title??title}</label>)}</div></>}
          <label>Anything to guide the writing? (optional)<textarea value={displayed?.instructions??instructions} onChange={event=>setInstructions(event.target.value)} placeholder="Mood, important details, or things to leave open…" maxLength={8000}/></label>
          {props.surface==='build'&&<div className="connected-page-modes" role="group" aria-label="How much to create">
            <label><input type="radio" name="page-mode" checked={(displayed?.mode??mode)==='scaffold'} onChange={()=>setMode('scaffold')}/>Scaffold — leave room to write</label>
            <label><input type="radio" name="page-mode" checked={(displayed?.mode??mode)==='build_out'} onChange={()=>setMode('build_out')}/>Build out — let Buddy develop it</label>
          </div>}
        </fieldset>
        {lookupError&&<p role="alert">{lookupError} Close and reopen to retry.</p>}
        {loading&&<p role="status">Finding existing people and places…</p>}
        {error&&<p role="alert">{error}</p>}
        {reviewDraftError&&reviewSeed&&<button type="button" onClick={()=>{setReviewDraftError('');setError('');}}>Try retaining review again</button>}
        <footer>{operation?.phase!=='complete'&&<button type="submit" disabled={busy||(!retained&&!identitiesChecked)||!!reviewDraftError||!origin||(!retained&&(!title.trim()||!locationChoice||relationships.length>0&&(!personLabel.trim()||!personChoice)))}>{busy?'Creating…':retained?'↻ Retry':'Create page'}</button>}
          {operation?.page&&createdPageAction(operation)}
          {props.surface==='plan'&&operation?.phase==='complete'&&<><p role="status">Page created. Your Plan is unchanged.</p><PlanConnectedPageContinuation operation={operation} worldId={world} ownerDocumentId={documentId} originalRequest={reviewSeed?.originalRequest}/><button type="button" onClick={finishPlanReview}>Done</button></>}
        </footer>
      </form>
    </dialog>,document.body)}
  </>;
}
