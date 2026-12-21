import {firstPlanSuggestionPlacement,planRootBoundaryPosition} from './planPlacementCatalog';
import {useEffect,useRef,useState} from 'react';
import {SurfacePageProposal,SurfaceProposalReview} from '../../surface/SurfacePageProposal';
import {canonical} from '../../shared/sourcePassageProtocol';
import {commandPlanAuthoringReview,readPlanAuthoringReview,PlanReviewRequestError,
  type PlanAuthoredProposal,type PlanAuthoringReview,type PlanReviewCommand,type PlanReviewOperation} from '../../api/planAuthoringReviewApi';
import type {CapturedPlanAuthoringTarget,ExpectedWorldPlanEditAgentBinding,PlanAuthoringIdentity,
  WorldPlanEditAgentBinding,WorldPlanEditBridge} from './planAgentEditProposal';

/** The same generated Plan action is shown on the page; chat owns only recovery controls. */
export function PlanPageProposal({proposal,bridge,identity,expectedBinding,getBinding,disabled,onVisible,onTerminal}: {
  proposal:PlanAuthoredProposal;bridge:WorldPlanEditBridge;identity:PlanAuthoringIdentity;
  expectedBinding:ExpectedWorldPlanEditAgentBinding;getBinding:()=>WorldPlanEditAgentBinding;
  disabled:boolean;onVisible:()=>void;onTerminal?:(state:"applied"|"discarded")=>void;
}) {
  const world=proposal.capture.world_id,action=proposal.origin.action_id;
  const scope=JSON.stringify([world,action,proposal.capture.document_id,identity.conversationId,identity.pointerRevision]);
  const current=useRef({scope,disabled,bridge,identity,expectedBinding,getBinding,onVisible});
  current.current={scope,disabled,bridge,identity,expectedBinding,getBinding,onVisible};
  const [review,setReview]=useState<PlanAuthoringReview|null>(null);
  useEffect(()=>{
    if (review?.state==="applied" || review?.state==="discarded") onTerminal?.(review.state);
  },[review?.state,onTerminal]);
  const sceneId=proposal.origin.selection_event_id;
  const scenePrefix=`<!-- dmb-playable-element:v2 kind=beat id=beat:${sceneId} beat_kind=spine -->\n## Opening Beat\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:${sceneId} -->\n`;
  const scene=proposal.replacement_markdown.startsWith(scenePrefix);
  const staleScene='The original Scene paragraph changed. Request a new suggestion on the current Plan.';
  const [text,setText]=useState(proposal.replacement_markdown);
  const [placement,setPlacement]=useState<CapturedPlanAuthoringTarget|null>(null);
  const [error,setError]=useState<string|null>(null),[busy,setBusy]=useState(false);
  const [pending,setPending]=useState<PlanReviewCommand|null>(null),[conflict,setConflict]=useState(false);
  const [inspected,setInspected]=useState(false);
  const generation=useRef(0),running=useRef(false),textRef=useRef(text);textRef.current=text;
  const key=`dmb:plan-proposal-review:v1:${encodeURIComponent(world)}:${action}`;
  const commandKey=`${key}:command`;
  function alive(epoch:number){return generation.current===epoch&&current.current.scope===scope;}
  function cache(markdown:string,revision:number){
    const bytes=JSON.stringify({action,origin:proposal.origin,revision,markdown});
    sessionStorage.setItem(key,bytes);
    if(sessionStorage.getItem(key)!==bytes)throw new Error('The local suggestion could not be retained. Its saved review is still available.');
  }
  function pendingCommand(){
    const raw=sessionStorage.getItem(commandKey);if(!raw)return null;
    const saved=JSON.parse(raw);
    if(saved.world!==world||saved.action!==action||!saved.command||typeof saved.command.command_id!=='string')
      throw new Error('The retained suggestion operation needs inspection. It was not resent.');
    return saved.command as PlanReviewCommand;
  }
  async function command(saved:PlanAuthoringReview|null,operation:PlanReviewOperation,origin:string,epoch:number){
    if(!alive(epoch)||current.current.disabled)throw new Error('Open the current Plan conversation before changing this suggestion.');
    if(pendingCommand())throw new Error('Check the previous suggestion operation before continuing.');
    const request={...operation,command_id:crypto.randomUUID(),origin_sha256:origin,expected_revision:saved?.revision??0} as PlanReviewCommand;
    return dispatch(request,epoch);
  }
  async function dispatch(request:PlanReviewCommand,epoch:number){
    const bytes=JSON.stringify({world,action,command:request});
    sessionStorage.setItem(commandKey,bytes);
    if(sessionStorage.getItem(commandKey)!==bytes)throw new Error('The operation was not sent because its exact identity could not be retained.');
    if(alive(epoch))setPending(request);
    try {
      const result=await commandPlanAuthoringReview(world,action,request);
      if(sessionStorage.getItem(commandKey)===bytes)sessionStorage.removeItem(commandKey);
      if(alive(epoch)){setPending(null);setReview(result);}
      return result;
    } catch(reason){
      // A definite server refusal did not mutate this command. A lost response
      // retains the exact command; only explicit retry may resend it.
      if(reason instanceof PlanReviewRequestError&&reason.status>=400&&reason.status<500){
        if(sessionStorage.getItem(commandKey)===bytes)sessionStorage.removeItem(commandKey);
        if(alive(epoch))setPending(null);
      }
      throw reason;
    }
  }
  async function show(saved:PlanAuthoringReview,epoch:number){
    if(saved.state!=='editing'||current.current.disabled)return;
    checkEditor();
    const capture = saved.capture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1'
      ? current.current.bridge.inspectComposedAuthoring?.(saved.capture)
      : await current.current.bridge.captureAuthoring?.(current.current.identity);
    if(!alive(epoch))return;
    if(!capture||capture.capture.editor_json!==saved.capture.editor_json
      ||capture.capture.draft_sha256!==saved.capture.draft_sha256
      ||capture.capture.base_revision!==saved.capture.base_revision
      ||capture.capture.base_content_sha256!==saved.capture.base_content_sha256){
      setPlacement(null);throw new Error(scene?staleScene:'The page changed. Inspect the current draft, then choose where this suggestion should go.');
    }
    if(saved.capture.schema==='dmb_plan_authoring_boundary_capture_v1'
      &&planRootBoundaryPosition(capture.target.editor,saved.capture.root_boundary)!==saved.capture.from)
      throw new Error('The saved location no longer identifies this page boundary. Choose a new placement.');
    // Display is inert and may use the old selection. Only explicit Save restores it.
    setPlacement({...capture,capture:saved.capture});current.current.onVisible();
  }
  function checkEditor(){
    const bridge=current.current.bridge;
    if (bridge.canCaptureAuthoring && !bridge.canCaptureAuthoring())
      throw new Error("The suggestion is saved, but the Adventure editor is unavailable.");
  }
  async function check(epoch:number,initial=false){
    const snapshot=await readPlanAuthoringReview(world,action);
    if(!alive(epoch))return;
    let saved=snapshot.review;
    let retained=pendingCommand();
    if(retained&&saved?.last_command_id===retained.command_id){sessionStorage.removeItem(commandKey);setPending(null);retained=null;}
    else setPending(retained);
    if(!saved&&!retained&&!current.current.disabled){
      checkEditor();
      saved=await command(null,{operation:'open'},snapshot.origin_sha256,epoch);
    }
    if(!alive(epoch)||!saved)return;
    if(saved.capture.document_id!==proposal.capture.document_id)throw new Error('The saved suggestion belongs to a different Plan.');
    if (proposal.capture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1'
      && canonical(saved.capture) !== canonical(proposal.capture))
      throw new Error('The saved suggestion refers to a different composed slot. Send a new request.');
    setReview(saved);setPlacement(null);
    const retired=saved.applications.at(-1);
    if(scene&&saved.state==='discarded'&&retired?.outcome==='superseded'){
      await current.current.bridge.reconcileAuthoring?.(action,retired.application_id);
      if(!alive(epoch))return;
    }
    const raw=sessionStorage.getItem(key),local=raw?JSON.parse(raw):null;
    if(local&&(local.action!==action||JSON.stringify(local.origin)!==JSON.stringify(proposal.origin)||typeof local.markdown!=='string'))
      throw new Error('The local suggestion copy belongs to another result. Both copies were preserved.');
    const localText=initial?(local?.markdown??saved.markdown):textRef.current;
    setText(localText);textRef.current=localText;
    const differs=localText!==saved.markdown&&(local?.revision??review?.revision)!==saved.revision;
    setConflict(differs);
    if(saved.state==='editing'&&!retained&&!differs)await show(saved,epoch);
  }
  useEffect(()=>{
    const epoch=++generation.current;setReview(null);setPlacement(null);setError(null);setPending(null);setConflict(false);setInspected(false);
    void check(epoch,true).catch(reason=>{if(alive(epoch))setError(reason instanceof Error?reason.message:'Suggestion review unavailable.');});
    return()=>{generation.current++;};
  },[scope,bridge]);
  async function work(run:(saved:PlanAuthoringReview,epoch:number)=>Promise<void>){
    if(running.current||current.current.disabled||!review)return;
    const epoch=generation.current;running.current=true;setBusy(true);setError(null);
    try {
      const snapshot=await readPlanAuthoringReview(world,action);if(!alive(epoch))return;
      if(!snapshot.review||snapshot.review.revision!==review.revision){
        setConflict(true);setPlacement(null);throw new Error('This suggestion changed in another tab. Check its saved review before continuing.');
      }
      await run(snapshot.review,epoch);
    } catch(reason){if(alive(epoch))setError(reason instanceof Error?reason.message:'Suggestion needs checking.');}
    finally{running.current=false;if(alive(epoch))setBusy(false);}
  }
  function keep(){void work(async(saved,epoch)=>{
    if(saved.state!=='editing'||conflict||pending)throw new Error('Resolve the saved review before applying.');
    const host=current.current;
    if(!host.bridge.restoreAuthoring||!host.bridge.prepareAuthoring||!host.bridge.saveAuthoring||!host.bridge.authoringTitle)
      throw new Error('This Plan has no proposal Save owner. The suggestion is retained.');
    const capture = placement ? firstPlanSuggestionPlacement(placement.target.editor, saved.capture) : saved.capture;
    const restored=await host.bridge.restoreAuthoring(capture,host.identity);if(!alive(epoch))return;
    const prepared=await host.bridge.prepareAuthoring(restored.target,textRef.current,action,host.expectedBinding,host.getBinding);
    if(!alive(epoch))return;
    if (!prepared.composed) {
      saved=await command(saved,{operation:'move',capture:restored.capture},saved.origin_sha256,epoch);
      if(!alive(epoch))return;
    }
    if(saved.markdown!==prepared.admitted.canonicalMarkdown)
      saved=await command(saved,{operation:'save',markdown:prepared.admitted.canonicalMarkdown},saved.origin_sha256,epoch);
    if(!alive(epoch))return;
    setText(saved.markdown);textRef.current=saved.markdown;cache(saved.markdown,saved.revision);
    const preparation = {application_id:crypto.randomUUID(),after_editor_json:prepared.afterEditorJson,
      after_editor_sha256:prepared.afterEditorSha256,after_markdown:prepared.afterMarkdown,after_draft_sha256:prepared.afterDraftSha256,
      after_title:host.bridge.authoringTitle()};
    saved=await command(saved, prepared.composed ? {...preparation, operation:'prepare_slot',
      after_page_presentation:prepared.composed.layout, after_page_presentation_sha256:prepared.composed.fingerprint}
      : {...preparation, operation:'prepare'}, saved.origin_sha256,epoch);
    if(!alive(epoch))return;
    const application=saved.applications.at(-1)!;setPlacement(null);
    const result=await host.bridge.saveAuthoring(restored.target,prepared,application,host.expectedBinding,host.getBinding,
      ()=>command(saved,{operation:'confirm',application_id:application.application_id},saved.origin_sha256,epoch));
    if(alive(epoch)){setReview(result);setError(null);sessionStorage.removeItem(key);}
  });}
  function choosePlacement(){void work(async(saved,epoch)=>{
    if(pending||conflict)throw new Error('Check the saved review and retained command before choosing placement.');
    const application=saved.applications.at(-1);
    if(saved.state==='applying'&&!inspected)throw new Error('Inspect the current draft before retiring its pending placement.');
    const savedCapture = saved.capture;
    const composed = savedCapture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1';
    const captured = composed ? current.current.bridge.inspectComposedAuthoring?.(savedCapture, application?.application_id)
      : await current.current.bridge.captureAuthoring?.(current.current.identity,saved.state==='applying'?application?.application_id:undefined);
    if(!alive(epoch))return;if(!captured)throw new Error('Choose a saved Plan target before continuing.');
    if(saved.state==='applying'){
      saved=await command(saved,{operation:composed?'resolve_before':'recover_placement',
        application_id:application!.application_id,capture:captured.capture},saved.origin_sha256,epoch);
      await current.current.bridge.reconcileAuthoring?.(action,application!.application_id);
    }else if(saved.state==='editing')saved=await command(saved,{operation:'move',capture:captured.capture},saved.origin_sha256,epoch);
    else throw new Error('This suggestion already has a terminal outcome.');
    if(alive(epoch)){setReview(saved);setPlacement(saved.state==='discarded'?null:{...captured,capture:saved.capture});setInspected(false);cache(textRef.current,saved.revision);current.current.onVisible();}
  });}
  function move(position:number){void work(async(saved,epoch)=>{
    if(saved.state!=='editing'||pending||conflict)throw new Error('Resolve the saved review before moving this suggestion.');
    const captured=await current.current.bridge.captureAuthoringAt?.(position,current.current.identity);
    if(!alive(epoch))return;if(!captured)throw new Error('This Plan has no placement owner.');
    saved=await command(saved,{operation:'move',capture:captured.capture},saved.origin_sha256,epoch);
    if(alive(epoch)){setReview(saved);setPlacement({...captured,capture:saved.capture});cache(textRef.current,saved.revision);}
  });}
  function finish(){void work(async(saved,epoch)=>{
    const application=saved.applications.at(-1);if(!application)throw new Error('No retained application is available.');
    const host=current.current,matches=await host.bridge.matchesAuthoringAfter?.(application);
    if(!alive(epoch))return;
    if(saved.state==='applying'&&!matches)throw new Error('The current draft differs from the pending after-copy. Inspect both copies and choose a new placement; it was not inserted again.');
    if(saved.state==='applying')saved=await command(saved,{operation:'confirm',application_id:application.application_id},saved.origin_sha256,epoch);
    if(saved.state!=='applied')throw new Error('The application has not been saved.');
    await host.bridge.acknowledgeAuthoring?.(saved.applications.at(-1)!);
    if(alive(epoch)){setReview(saved);setPlacement(null);sessionStorage.removeItem(key);}
  });}
  const locked=busy||disabled;
  const composed = review?.capture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1';
  const previewPlacement = placement && review ? firstPlanSuggestionPlacement(placement.target.editor, review.capture) : null;
  const firstDraftBelowTitle = Boolean(previewPlacement && previewPlacement !== review?.capture);
  return <>
    {placement&&review?.state==='editing'&&!conflict?<SurfacePageProposal editor={placement.target.editor} position={composed ? placement.target.from : previewPlacement?.from ?? review.capture.from}
      editorJson={review.capture.editor_json} placementId={`plan-proposal:${action}`} revealKey={1} busy={locked}
      onMove={!scene&&!composed&&bridge.captureAuthoringAt?move:undefined}
      onStale={()=>{if(running.current)return;setPlacement(null);setError(scene?staleScene:'The page changed. Inspect it and choose a new placement for this retained suggestion.');}}>
      {firstDraftBelowTitle && <p className="plan-proposal-placement">This suggestion goes below the Adventure title.</p>}
      {scene && <p className="plan-proposal-placement">This scene replaces the selected paragraph under a new Opening Beat.</p>}
      <SurfaceProposalReview markdown={scene && text.startsWith(scenePrefix) ? text.slice(scenePrefix.length) : text} busy={locked||Boolean(pending)} error={error}
        onChange={value=>{const next=scene?scenePrefix+value:value;try{cache(next,review.revision);setText(next);textRef.current=next;}catch(reason){setError(String(reason));}}}
        onSave={keep} onDiscard={()=>{void work(async(saved,epoch)=>{const result=await command(saved,{operation:'discard'},saved.origin_sha256,epoch);
          if(alive(epoch)){setReview(result);setPlacement(null);sessionStorage.removeItem(key);}});}}/>
    </SurfacePageProposal>:null}
    <div className="plan-proposal-status" aria-label="Plan suggestion">
      {!(onTerminal && (review?.state==="applied" || review?.state==="discarded")) &&
      <span>{review?.state==='applied'?'Suggestion saved on the Plan.':review?.state==='discarded'?'Suggestion discarded.':placement?'Review the suggestion on your Plan.':'Your Plan suggestion is retained.'}</span>}
      {(!review || !['applied','discarded'].includes(review.state) || error || pending || conflict) &&
      <button type="button" disabled={busy} onClick={()=>{const epoch=generation.current;setError(null);void check(epoch).catch(reason=>{if(alive(epoch))setError(String(reason));});}}>Check saved review</button>}
      {conflict?<><p>The saved review and your local edit differ.</p>
        <button type="button" disabled={locked||Boolean(pending)} onClick={()=>{if(review){cache(text,review.revision);setConflict(false);void show(review,generation.current).catch(reason=>setError(String(reason)));}}}>Keep my local edit</button>
        <button type="button" disabled={locked||Boolean(pending)} onClick={()=>{if(review){cache(review.markdown,review.revision);setText(review.markdown);textRef.current=review.markdown;setConflict(false);void show(review,generation.current).catch(reason=>setError(String(reason)));}}}>Use saved review</button></>:null}
      {pending?<button type="button" disabled={locked} onClick={()=>{const epoch=generation.current;setBusy(true);void dispatch(pending,epoch)
        .then(()=>check(epoch)).catch(reason=>{if(alive(epoch))setError(String(reason));}).finally(()=>{if(alive(epoch))setBusy(false);});}}>Retry exact {pending.operation} operation</button>:null}
      {!scene&&!composed&&!placement&&review?.state==='editing'?<button type="button" disabled={locked||conflict||Boolean(pending)} onClick={choosePlacement}>Use current page placement</button>:null}
      {review?.state==='applying'?<><label><input type="checkbox" checked={inspected} disabled={locked} onChange={event=>setInspected(event.target.checked)}/>I inspected the current draft and retained suggestion.</label>
        <button type="button" disabled={locked||!inspected||Boolean(pending)} onClick={choosePlacement}>
          {scene?'Retire pending Scene without saving':composed?'Retire pending Save from original draft':'Retire pending placement'}
        </button>
        <button type="button" disabled={locked||Boolean(pending)} onClick={finish}>Finish pending Save</button></>:null}
      {review?.state==='applied'?<button type="button" disabled={locked||Boolean(pending)} onClick={finish}>Acknowledge saved result</button>:null}
      {!placement&&error?<p role="alert">{error}</p>:null}
    </div>
  </>;
}
