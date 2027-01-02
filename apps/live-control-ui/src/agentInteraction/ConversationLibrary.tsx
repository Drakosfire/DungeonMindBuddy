import {CreativeChoices} from './CreativeChoices';
import {guestBuildActive} from '../guestWorld/guestBuildSession';
import {PassageAttachment} from "./SelectionDiscussion";
import { mountConversationDialog } from "./mountConversationDialog";
import {conversationLifecycles} from '../api/types';
import {deliveryNotice} from './deliveryNotice';
import {SurfaceGraphReferenceInput} from '../surface/SurfaceGraphReferenceInput';
import {ConversationExport} from './ConversationExport';
import {LiveApiError} from '../api/liveApi';
import {groupRetryLineage} from './conversationAttemptGroups';
import {ConversationRetryAttempts} from './ConversationRetryAttempts';
import {LibrarySelectionActions,useLibrarySelection} from '../shared/LibrarySelection';
import {memo,useEffect,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {listConversations,readConversationName,readConversationTurns,readConversationMessages,renameConversation,type ConversationSummary,type LibraryTurn,type ResumeConversationCommand,type ConversationLifecycleOperation,type ConversationLibraryFilter} from '../api/conversationLibraryApi';
import {WorldPlanAgentAnswer} from '../planSurface/components/WorldPlanAgentAnswer';
import {BuddyInlineRetrieval} from '../planSurface/components/BuddyInlineRetrieval';
import {BuddyContextTraceLoader} from '../planSurface/components/BuddyContextTraceLoader';
import {BuddyTurnInspection} from '../planSurface/components/BuddyTurnInspection';
import type {BulkConversationOperation, BulkConversationPlan, BulkConversationResult} from './conversationBulkLifecycle';
import './ConversationLibrary.css';
import {libraryNotice} from './conversationLibraryFeedback';
export function ConversationLibrary({worldId,onClose,pointer,onContinue,onLifecycle,onBulkLifecycle,onRefreshHistory,continueDisabledReason,deleteDisabledReason=continueDisabledReason,lifecycleDisabledReason=continueDisabledReason}:{worldId:string;onClose:()=>void;pointer?:{revision:number;activeId:string|null};onContinue?:(command:ResumeConversationCommand)=>Promise<void>;onLifecycle?:(command:ResumeConversationCommand,operation:ConversationLifecycleOperation)=>Promise<void>;onBulkLifecycle?:(plan:BulkConversationPlan,isCurrent:()=>boolean)=>Promise<BulkConversationResult>;onRefreshHistory?:()=>void;continueDisabledReason?:string|null;deleteDisabledReason?:string|null;lifecycleDisabledReason?:string|null}){
 const [renaming,setRenaming]=useState(false);
 const actionMenu=useRef<HTMLDetailsElement>(null);
 const filterControl=useRef<HTMLInputElement>(null);
 const trashViewControl=useRef<HTMLButtonElement>(null);
 const searchToggle=useRef<HTMLButtonElement>(null);
 const searchField=useRef<HTMLInputElement>(null);
 const [searchOpen,setSearchOpen]=useState(false);
 useLayoutEffect(()=>{if(searchOpen)searchField.current?.focus();},[searchOpen]);
 const [lifecycleNotice,setLifecycleNotice]=useState('');
 const [titleFilter,setTitleFilter]=useState('');
 const [bulkSelection,setBulkSelection]=useState<Map<string,string>>(new Map());
 const [bulkResult,setBulkResult]=useState<BulkConversationResult|null>(null);
 const [bulkError,setBulkError]=useState('');
 const [bulkOperation,setBulkOperation]=useState<BulkConversationOperation|null>(null);
 const [bulkBusy,setBulkBusy]=useState(false);
 const bulkInFlight=useRef(false);
 const bulkRetry=bulkResult?.retry??null;
 const [fullDetails,setFullDetails]=useState(false);
 const [continuing,setContinuing]=useState(false);
 const pendingOperation=useRef<'reopen'|ConversationLifecycleOperation|null>(null);
 const pendingResume=useRef<ResumeConversationCommand|null>(null),continueInFlight=useRef(false);
 useEffect(()=>{pendingResume.current=null;pendingOperation.current=null;continueInFlight.current=false;setContinuing(false);},[worldId]);
 const mounted=useRef(true),scope=useRef({worldId});
 if(scope.current.worldId!==worldId)scope.current={worldId};
 const detailRequest=useRef<AbortController|null>(null);
 const listRequest=useRef<AbortController|null>(null);
 const listEpoch=useRef(0),detailEpoch=useRef(0),pageBusy=useRef(false);
 const [filter,setFilter]=useState<Exclude<ConversationLibraryFilter,'all'|'archived'>>('recent'),[items,setItems]=useState<ConversationSummary[]>([]),[listOwner,setListOwner]=useState(worldId);
 const [next,setNext]=useState<string|null>(null),[listing,setListing]=useState(true),[listError,setListError]=useState('');
 const [selected,setSelected]=useState<string|null>(null),[detail,setDetail]=useState<ConversationSummary|null>(null),[turns,setTurns]=useState<LibraryTurn[]>([]);
 const [before,setBefore]=useState<number|null>(null),[loading,setLoading]=useState(false),[error,setError]=useState('');
 const [title,setTitle]=useState(''),[saving,setSaving]=useState(false),[notice,setNotice]=useState('');
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;listEpoch.current++;detailEpoch.current++;};},[]);
 const alive=(owner:typeof scope.current)=>mounted.current&&scope.current===owner;
 function clearReader(){
  detailEpoch.current++;
  detailRequest.current?.abort();
  detailRequest.current=null;
  setSelected(null);setDetail(null);setTurns([]);setBefore(null);
  setLoading(false);setRenaming(false);setSaving(false);setTitle('');setError('');setNotice('');
 }
 function startDetailRead(){
  detailRequest.current?.abort();
  const request=new AbortController();
  detailRequest.current=request;
  return request;
 }
 async function readPage(id:string,before?:number,details=fullDetails,signal?:AbortSignal){
  if(details)return readConversationTurns(worldId,id,before,signal);
  const page=await readConversationMessages(worldId,id,before,signal);
  return {turns:page.messages.map(row=>({...row,reply_object:null,retry_context:null})),next_before_sequence:page.next_before_sequence};
 }
 const [originTurn,setOriginTurn]=useState<string>();
 async function select(id:string,details=fullDetails,summary?:ConversationSummary,origin?:{sequence:number;turn:string}){
  setOriginTurn(undefined);
  const owner=scope.current,epoch=++detailEpoch.current;
  setSelected(id);setRenaming(false);if(id!==selected||detail?.world_id!==worldId)setDetail(null);setTurns([]);setBefore(null);setLoading(true);setSaving(false);setError('');setNotice('');
  const request=startDetailRead();
  try{const [meta,page]=await Promise.all([summary ?? readConversationName(worldId,id,request.signal),readPage(id,origin?origin.sequence+1:undefined,details,request.signal)]);
   if(!alive(owner)||epoch!==detailEpoch.current)return;if(origin){
     if(!page.turns.some(t=>t.turn_id===origin.turn&&t.sequence===origin.sequence))throw new Error('Origin unavailable');
     setOriginTurn(origin.turn);setNotice('Showing messages through the selected source. Select the conversation to see the latest messages.');
   }
   setDetail(meta);setTitle(meta.title);setTurns(page.turns);setBefore(page.next_before_sequence);
  }catch(reason){if(alive(owner)&&epoch===detailEpoch.current)setError(libraryNotice("read",reason));}
  finally{if(detailRequest.current===request){request.abort();detailRequest.current=null;}if(alive(owner)&&epoch===detailEpoch.current)setLoading(false);}
 }
 async function loadList(older=false){
  if(older&&pageBusy.current)return;
  const readerAtStart=detailEpoch.current;
  const owner=scope.current,epoch=++listEpoch.current;pageBusy.current=true;setListing(true);setListError('');
  listRequest.current?.abort();
  const request=new AbortController();
  listRequest.current=request;
  try{const page=await listConversations(worldId,filter,older?next??undefined:undefined,request.signal);
   if(!alive(owner)||epoch!==listEpoch.current)return;
   setListOwner(worldId);setItems(old=>older?[...new Map([...old,...page.items].map(item=>[item.conversation_id,item])).values()]:page.items);setNext(page.next_before);
   if(!older&&readerAtStart===detailEpoch.current){
    const initial=page.items.find(item=>item.status==='active')??page.items[0];
    if(initial)void select(initial.conversation_id,fullDetails,initial);
    else clearReader();
   }
  }catch(reason){if(alive(owner)&&epoch===listEpoch.current)setListError(libraryNotice("list",reason));}
  finally{if(listRequest.current===request)listRequest.current=null;if(alive(owner)&&epoch===listEpoch.current){setListing(false);pageBusy.current=false;}}
 }
 useEffect(()=>{clearReader();setLifecycleNotice('');setItems([]);
  setBulkSelection(new Map());setBulkResult(null);setBulkError('');setBulkOperation(null);setTitleFilter('');setBulkBusy(false);bulkInFlight.current=false;setNext(null);void loadList();return()=>{listEpoch.current++;detailEpoch.current++;listRequest.current?.abort();detailRequest.current?.abort();};},[worldId,filter]);
 async function olderTurns(){
  if(!selected||before===null||loading)return;
  const owner=scope.current,epoch=detailEpoch.current,id=selected,cursor=before;setLoading(true);setError('');
  const request=startDetailRead();
  try{const page=await readPage(id,cursor,fullDetails,request.signal);if(!alive(owner)||epoch!==detailEpoch.current)return;
   setTurns(old => {
    const incomingIds = new Set(page.turns.map(turn => turn.turn_id));
    if (
      incomingIds.size === page.turns.length &&
      (!old.length || !page.turns.length || page.turns[page.turns.length - 1].sequence < old[0].sequence) &&
      old.every(turn => {
       if (incomingIds.has(turn.turn_id)) return false;
       incomingIds.add(turn.turn_id);
       return true;
      })
    ) {
      return [...page.turns, ...old];
    }
    return [...new Map([...page.turns, ...old].map(turn => [turn.turn_id, turn])).values()]
      .sort((a, b) => a.sequence - b.sequence);
   });
   setBefore(page.next_before_sequence);
  }catch(reason){if(alive(owner)&&epoch===detailEpoch.current)setError(libraryNotice("earlier",reason));}
  finally{if(detailRequest.current===request){request.abort();detailRequest.current=null;}if(alive(owner)&&epoch===detailEpoch.current)setLoading(false);}
 }
 async function save(){
  if(!detail||saving)return;
  const owner=scope.current,epoch=detailEpoch.current,id=detail.conversation_id;setSaving(true);setError('');setNotice('');
  try{const renamed=await renameConversation(worldId,id,title,detail.name_revision);if(!alive(owner)||epoch!==detailEpoch.current)return;
   setDetail(renamed);setItems(old=>old.map(item=>item.conversation_id===id?renamed:item));setNotice('Name saved.');setRenaming(false);
  }catch(reason){if(alive(owner)&&epoch===detailEpoch.current)setError(libraryNotice("rename",reason));}
  finally{if(alive(owner)&&epoch===detailEpoch.current)setSaving(false);}
 }
 async function reloadName(){
  if(!selected)return;const owner=scope.current,epoch=++detailEpoch.current,id=selected;setSaving(false);setError('');setNotice('');
  const request=startDetailRead();
  setLoading(false);
  try{const meta=await readConversationName(worldId,id,request.signal);if(alive(owner)&&epoch===detailEpoch.current){setDetail(meta);setTitle(meta.title);}}
  catch(reason){if(alive(owner)&&epoch===detailEpoch.current)setError(libraryNotice("name",reason));}
  finally{if(detailRequest.current===request)detailRequest.current=null;}
 }
 async function continueSelected(operation:'reopen'|ConversationLifecycleOperation='reopen'){
  if(!detail||!pointer||continueInFlight.current||continuing||bulkInFlight.current||bulkRetry||(operation==='reopen'?continueDisabledReason:lifecycleDisabledReason))return;
  if(operation==='reopen'?(detail.status!=='archived'||!onContinue):!onLifecycle)return;
  const owner=scope.current,id=detail.conversation_id;
  if(pendingResume.current&&(pendingResume.current.conversation_id!==id||pendingOperation.current!==operation)){setError('Refresh the current conversation before switching to another.');return;}
  const command=pendingResume.current??{world_id:worldId,conversation_id:id,command_id:crypto.randomUUID(),expected_pointer_revision:pointer.revision,expected_active_conversation_id:pointer.activeId};
  pendingResume.current=command;pendingOperation.current=operation;continueInFlight.current=true;setContinuing(true);setError('');setLifecycleNotice('');
  try{
   if(operation==='reopen')await onContinue!(command);else await onLifecycle!(command,operation);
   if(!alive(owner))return;
   pendingResume.current=null;pendingOperation.current=null;
   if(operation!=='reopen'){
    clearReader();
    setItems(old=>old.filter(item=>item.conversation_id!==id));
    setLifecycleNotice(operation==='archive'?'Conversation archived.':operation==='trash'?'Conversation moved to Trash.'
     :detail.library_archived?'Conversation restored to Archived.':'Conversation restored to Recent.');
   }
   void loadList();
  }
  catch(reason){if(alive(owner)){
   if(reason instanceof LiveApiError&&[401,403,404,409,422].includes(reason.status)){
    pendingResume.current=null;pendingOperation.current=null;
   }
   setError(libraryNotice("change",reason));
  }}
  finally{if(alive(owner)){continueInFlight.current=false;setContinuing(false);}}
 }
 function makePlan(operation:BulkConversationOperation,selection:ReadonlyMap<string,string>):BulkConversationPlan|null{
  if(!pointer||!selection.size)return null;
  const loadedTitles=new Map(items.map(item=>[item.conversation_id,item.title]));
  return {
   worldId, pointer, operation,
   targets:Array.from(selection,([conversationId,title])=>({conversationId,title:loadedTitles.get(conversationId)??title,commandId:crypto.randomUUID()})),
  };
 }

 async function applyBulk(plan:BulkConversationPlan|null){
  if(!onBulkLifecycle||!plan||plan.worldId!==worldId||!pointer||bulkInFlight.current||
   continueInFlight.current||(plan.operation==='delete'?deleteDisabledReason:lifecycleDisabledReason)||pendingResume.current)return;
  const owner=scope.current;
  if(!bulkRetry)setBulkResult(null);
  bulkInFlight.current=true;setBulkBusy(true);setBulkOperation(plan.operation);setBulkError('');setLifecycleNotice('');
  try{
   const result=await onBulkLifecycle(plan,()=>alive(owner));
   if(!alive(owner))return;
   const applied=new Set(result.applied.map(target=>target.conversationId));
   settle(applied);
   setBulkResult(previous=>bulkRetry&&previous
    ? {...result,applied:[...previous.applied,...result.applied],failed:[...previous.failed,...result.failed]}
    :result);
   setItems(previous=>previous.filter(item=>!applied.has(item.conversation_id)));
   if(selected&&applied.has(selected))clearReader();
   void loadList();
  }catch(reason){if(alive(owner))setBulkError(libraryNotice("bulk",reason));}
  finally{if(alive(owner)){bulkInFlight.current=false;setBulkBusy(false);}}
 }

 useEffect(()=>{
  const singleDeleteFinished=bulkOperation==='delete'&&!bulkBusy&&bulkResult?.applied.length&&!bulkSelection.size;
  if(lifecycleNotice&&!continuing||singleDeleteFinished)(filter==='trashed'?trashViewControl:filterControl).current?.focus();
 },[lifecycleNotice,continuing,bulkOperation,bulkSelection.size,bulkBusy,bulkResult,filter]);
 const [choicesWorld,setChoicesWorld]=useState<string|null>(null);
 const choices=choicesWorld===worldId&&!guestBuildActive();
 const switchRef=useRef<HTMLButtonElement>(null);
 useEffect(()=>setChoicesWorld(null),[worldId]);
 const ownDetail=detail?.world_id===worldId?detail:null;
 const libraryBusy=continuing||bulkBusy;
 const appliedLabel=bulkOperation==='delete'?'permanently deleted':bulkOperation==='restore'?'restored':'moved to Trash';
 const lifecycleDisabled=libraryBusy||!pointer||Boolean(lifecycleDisabledReason);
 const batchDisabled=lifecycleDisabled||Boolean(pendingResume.current);
 const deleteDisabled=libraryBusy||!pointer||Boolean(deleteDisabledReason||pendingResume.current);
 const batchBlocker=pendingResume.current?'A previous action is unconfirmed. Reopen Conversations to check its saved state.'
  :deleteDisabledReason??(!pointer?'Conversation history is loading.':null);
 const {visible:visibleItems, hidden:hiddenSelectionCount, toggle:toggleBulkSelection, settle, actions}=useLibrarySelection(
  listOwner===worldId?items:[],titleFilter,conversationRows,bulkSelection,setBulkSelection,
 );
 const bulkDeleteBlocker=batchBlocker??(!bulkRetry&&hiddenSelectionCount>0?'Show all selected conversations or clear the selection.':null);

 return createPortal(<dialog ref={mountConversationDialog} className="conversation-library" aria-label="Conversations" onKeyDown={event=>{
  if(event.key==='Escape'&&actionMenu.current?.open){event.preventDefault();event.stopPropagation();actionMenu.current.open=false;actionMenu.current.querySelector('summary')?.focus();}
 }} onCancel={event=>{event.preventDefault();if(!bulkBusy&&!bulkRetry)onClose();}}>
  <header className="conversation-library__shell-header"><h2>{choices?'GM choices':'Conversations'}</h2>
   {!guestBuildActive()&&<button type="button" ref={switchRef} className="gm-switch"
     disabled={libraryBusy||saving||Boolean(bulkRetry)||renaming}
     onClick={()=>setChoicesWorld(choices?null:worldId)}>{choices?'Conversations':'GM choices'}</button>}
   <button type="button" className="conversation-library__close" aria-label="Close conversations" disabled={bulkBusy||Boolean(bulkRetry)} onClick={onClose}>×</button></header>
  {choices?<CreativeChoices key={worldId} worldId={worldId} open={source=>{
    setChoicesWorld(null);switchRef.current?.focus();setFullDetails(false);void select(source.conversation,false,undefined,source);
  }}/>:<div className="conversation-library__panes"><nav aria-label="Saved conversations">
   <div className="conversation-library__list-tools">
    <label><input ref={filterControl} type="checkbox" checked={filter==='explicitly_archived'}
     disabled={libraryBusy||Boolean(bulkRetry)} onChange={event=>setFilter(event.target.checked?'explicitly_archived':'recent')}/> Show archived</label>
    <button ref={searchToggle} type="button" className="conversation-library__toolbar-icon" aria-label="Search conversations"
     title="Search conversations" aria-expanded={searchOpen} aria-controls="conversation-library-search" onClick={()=>{
      if(searchOpen)setTitleFilter('');
      setSearchOpen(!searchOpen);
     }}>
     <svg aria-hidden="true" viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/></svg>
    </button>
    {onBulkLifecycle&&<button type="button" className="conversation-library__toolbar-icon" aria-label="Delete selected permanently"
     title="Delete selected permanently" disabled={deleteDisabled||!bulkSelection.size||hiddenSelectionCount>0||Boolean(bulkRetry)}
     aria-describedby={bulkDeleteBlocker&&bulkSelection.size&&!bulkBusy?"conversation-library-batch-blocker":undefined}
     onClick={()=>void applyBulk(makePlan('delete',bulkSelection))}>
     <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M3 6h18M9 6V4h6v2M5 6l1 14h12l1-14M10 10v6M14 10v6"/></svg>
    </button>}
    <button ref={trashViewControl} type="button" aria-pressed={filter==='trashed'} disabled={libraryBusy||Boolean(bulkRetry)}
     onClick={()=>setFilter(filter==='trashed'?'recent':'trashed')}>Trash</button>
    <button type="button" className="conversation-library__toolbar-icon" aria-label="Refresh conversations" title="Refresh conversations"
     disabled={listing||libraryBusy} onClick={()=>{onRefreshHistory?.();void loadList();}}>↻</button>
   </div>
   <div id="conversation-library-search" hidden={!searchOpen} className="conversation-library__search">
    <input ref={searchField} type="search" aria-label="Search loaded conversations" placeholder="Search loaded conversations"
     value={titleFilter} onChange={event=>setTitleFilter(event.target.value)} onKeyDown={event=>{
      if(event.key!=='Escape')return;
      event.preventDefault();event.stopPropagation();setTitleFilter('');setSearchOpen(false);searchToggle.current?.focus();
     }}/>
   </div>
   {onBulkLifecycle&&<div className="conversation-library__bulk">
    <div className="conversation-library__batch-actions">
     <LibrarySelectionActions actions={actions} disabled={libraryBusy||Boolean(bulkRetry)} />
    </div>
    {bulkSelection.size>0&&<>
     <p role="status">{bulkSelection.size} selected in {filter==='trashed'?'Trash':filter==='explicitly_archived'?'Archived':'Recent'}{hiddenSelectionCount>0&&` (${hiddenSelectionCount} outside this view)`}</p>
     {bulkDeleteBlocker&&!bulkBusy&&<p role="status" id="conversation-library-batch-blocker">Deletion unavailable. {bulkDeleteBlocker}</p>}
     {filter==='trashed'&&!bulkRetry&&<button type="button" disabled={batchDisabled||!bulkSelection.size}
      onClick={()=>void applyBulk(makePlan('restore',bulkSelection))}>Restore selected</button>}
    </>}
    {bulkRetry&&<>
     <button type="button" disabled={bulkRetry.operation==='delete'?deleteDisabled:batchDisabled} onClick={()=>void applyBulk(bulkRetry)}>Retry unconfirmed action</button>
     <button type="button" disabled={bulkBusy} onClick={()=>{
      setBulkResult(previous=>previous&&{...previous,retry:null});setBulkSelection(new Map());void loadList();
     }}>Clear selection and refresh</button>
    </>}
    {bulkBusy&&<p role="status">{bulkOperation==='delete'?'Deleting conversations…':'Updating conversations…'}</p>}
    {bulkError&&<p role="alert">{bulkError}</p>}
    {bulkResult&&<>
     <p role="status">{bulkResult.applied.length} {appliedLabel}. {bulkResult.failed.length} failed. {bulkResult.stopped.length} {bulkRetry?'unconfirmed or waiting':'skipped'}.</p>
     <details><summary>Results by conversation</summary><ul>
      {bulkResult.applied.map(target=><li key={target.commandId}>{target.title}: {appliedLabel}</li>)}
      {bulkResult.failed.map(({target,reason})=><li key={target.commandId}>{target.title}: {reason}</li>)}
      {bulkResult.stopped.map((target,index)=><li key={target.commandId}>{target.title}: {bulkRetry&&index===0?'Result unconfirmed':'Awaiting your action'}</li>)}
     </ul></details>
    </>}
   </div>}
   {lifecycleNotice&&<p role="status">{lifecycleNotice}</p>}
   {listError&&<p role="alert">{listError}<button type="button" onClick={()=>void loadList()}>Retry list</button></p>}
   <div className="conversation-library__list"><ul>{visibleItems.map(item=><li key={item.conversation_id} className={onBulkLifecycle?'conversation-library__selectable-row':undefined}>
    {onBulkLifecycle&&<input type="checkbox" aria-label={`Select ${item.title}`} checked={bulkSelection.has(item.conversation_id)}
     disabled={libraryBusy||Boolean(bulkRetry)} onChange={()=>toggleBulkSelection(item)}/>}
    <button type="button" disabled={libraryBusy} aria-pressed={selected===item.conversation_id} title={item.title} onClick={()=>void select(item.conversation_id)}>
    <ConversationRowLabel item={item}/></button></li>)}</ul>
   {listing&&<p role="status">Loading conversations…</p>}{!listing&&!items.length&&!listError&&<p>{filter==='trashed'?'Trash is empty.':filter==='explicitly_archived'?'No archived conversations.':'No recent conversations.'}</p>}
   {!listing&&items.length>0&&!visibleItems.length&&<p>No loaded conversations match.</p>}
   {next&&<button type="button" className="conversation-library__more" disabled={listing||libraryBusy} onClick={()=>void loadList(true)}>More conversations</button>}</div>
  </nav><section className="conversation-library__reader" aria-label="Selected conversation">
   {ownDetail&&<header className="conversation-library__conversation-header">
    <div className="conversation-library__heading"><h3 title={ownDetail.title}>{ownDetail.title}</h3><p>{ownDetail.status==='active'?'Current conversation':ownDetail.status==='trashed'?'In Trash':ownDetail.library_archived?'Archived conversation':'Saved conversation'} · Read-only transcript</p></div>
    <div className="conversation-library__actions">
     {onContinue&&ownDetail.status==='archived'&&<button type="button" className="conversation-library__primary" aria-label="Continue conversation" title={continueDisabledReason??'Your unsent message and references are kept. Saved pages and previous actions stay unchanged.'} disabled={loading||libraryBusy||!pointer||Boolean(continueDisabledReason)} onClick={()=>void continueSelected()}>{continuing?'Continuing…':'Continue conversation'}</button>}
     {onLifecycle&&ownDetail.status==='trashed'&&<button type="button" className="conversation-library__primary" disabled={loading||lifecycleDisabled||Boolean(bulkRetry)||Boolean(pendingResume.current
       && (pendingResume.current.conversation_id!==ownDetail.conversation_id||pendingOperation.current!=='restore'))} onClick={()=>void continueSelected('restore')}>{continuing?'Restoring…':'Restore conversation'}</button>}
     <details key={`${worldId}:${ownDetail.conversation_id}`} ref={actionMenu} className="conversation-library__action-menu"><summary aria-label="Conversation actions" title="Conversation actions">•••</summary><div className="conversation-library__menu">
      <button type="button" disabled={loading||libraryBusy} onClick={()=>{setRenaming(true);if(actionMenu.current)actionMenu.current.open=false;}}>Rename conversation</button>
      {onBulkLifecycle&&<button type="button"
       disabled={loading||deleteDisabled||Boolean(bulkRetry)} onClick={()=>
        void applyBulk(makePlan('delete',new Map([[ownDetail.conversation_id,ownDetail.title]])))}>
       Delete permanently
      </button>}
      <fieldset className="conversation-library__exports" disabled={loading||libraryBusy}><ConversationExport key={`${worldId}:${ownDetail.conversation_id}`} worldId={worldId} conversationId={ownDetail.conversation_id}/></fieldset>
      {onLifecycle&&ownDetail.status!=='trashed'&&!ownDetail.library_archived&&<button type="button" disabled={loading||libraryBusy||lifecycleDisabled} onClick={()=>void continueSelected('archive')}>Archive conversation</button>}
     </div></details>
    </div>
    {continueDisabledReason&&<p className="conversation-library__availability" role="status">{continueDisabledReason}</p>}
    {ownDetail.status==='trashed'&&<p className="conversation-library__availability">Restore this conversation to return it to history.</p>}
   </header>}
   {ownDetail&&renaming&&<form className="conversation-library__rename" onSubmit={event=>{event.preventDefault();void save();}}><label>Conversation name<input autoFocus value={title} onChange={event=>setTitle(event.target.value)} maxLength={160} disabled={saving}/></label><button type="submit" disabled={saving||!title.trim()}>{saving?'Saving…':'Save name'}</button><button type="button" disabled={saving} onClick={()=>{setTitle(ownDetail.title);setRenaming(false);}}>Cancel</button>{error&&<button type="button" onClick={()=>void reloadName()}>Reload saved name</button>}</form>}
   {ownDetail&&<div className="conversation-library__view-bar"><span>{fullDetails?'Full saved details':'Saved-message preview'}</span><button type="button" disabled={loading||libraryBusy||saving} title={fullDetails?'Return to the saved messages.':'Include references, saved objects and previous attempts.'} onClick={()=>{const details=!fullDetails;setFullDetails(details);void select(ownDetail.conversation_id,details,ownDetail);}}>{fullDetails?'Show message preview':'Load saved details'}</button></div>}
   <div className="conversation-library__transcript" aria-busy={loading}>
   {notice&&<p role="status">{notice}</p>}
   {error&&<p role="alert">{error}</p>}{loading&&<p role="status">Loading messages…</p>}
   {before!==null&&<button type="button" disabled={loading} onClick={()=>void olderTurns()}>Earlier messages</button>}
   {ownDetail&&<SavedTranscript originTurn={originTurn} turns={turns} worldId={worldId} conversationId={ownDetail.conversation_id} fullDetails={fullDetails}/>}
   {ownDetail&&!loading&&!turns.length&&<p>No messages in this conversation yet.</p>}
  </div></section></div>}
 </dialog>,document.body);
}

const ConversationRowLabel=memo(function ConversationRowLabel({item}:{item:ConversationSummary}){
 const status=item.status==='active'?'Current':item.status==='trashed'?'Trash':item.library_archived?'Archived':'Saved';
 return <>
  <strong>{item.title}</strong>
  <span><span className={item.status==='active'?'conversation-library__current':undefined}>{status}</span> · {item.turn_count} {item.turn_count===1?'turn':'turns'} · {new Date(item.updated_at).toLocaleDateString()}</span>
 </>;
});

const SavedTranscript=memo(function SavedTranscript({turns,worldId,conversationId,fullDetails,originTurn}:{
 originTurn?:string;
 turns:LibraryTurn[];
 worldId:string;
 conversationId:string;
 fullDetails:boolean;
}){
 const originRef=useRef<HTMLElement>(null);
 useLayoutEffect(()=>{if(originTurn)originRef.current?.focus();},[originTurn]);
 return groupRetryLineage(turns,t=>t.retry_context).map(({item:turn,historical})=>{const content=<article key={turn.turn_id}
    {...(originTurn===turn.turn_id?{ref:originRef,tabIndex:-1,'data-choice-origin':true}:{})}>
    <h3>You</h3><p className="conversation-library__question">{turn.user_text}</p>
    {turn.selected_passage && <PassageAttachment passage={turn.selected_passage}/>}
    {turn.authored_references&&<SurfaceGraphReferenceInput worldId={worldId} label="Message references" readOnly value={turn.authored_references.references} onChange={()=>{}}/>}<h3>Buddy</h3>
    {turn.assistant_text&&<WorldPlanAgentAnswer answer={turn.assistant_text}/>}
    {turn.reply_object?.kind==='questions'&&<section aria-label="Saved clarifying questions"><h4>Clarifying questions</h4><ol>{turn.reply_object.questions.map((q,i)=><li key={i}>{q.text}</li>)}</ol></section>}
    {turn.reply_object?.kind==='page_object'&&<p>{turn.reply_object.object_kind==='plan'?'Work plan proposed on page.':turn.reply_object.object_kind==='connected_page'?'Connected-page review prepared.':'Relationship review prepared.'}{' '}<a href={'/'+turn.reply_object.source.surface_id+'?'+new URLSearchParams({world:turn.reply_object.source.world_id,documentId:turn.reply_object.source.document_id})}>Open source page</a></p>}
    {!turn.assistant_text&&!turn.reply_object&&<p>{deliveryNotice(turn.status) ?? (!fullDetails&&turn.status==='completed'?'Load saved details to inspect this reply.':['failed','interrupted'].includes(turn.status)?'This reply did not finish.':['accepted','running'].includes(turn.status)?'Reply in progress.':'No saved reply.')}</p>}
    {fullDetails&&turn.retry_context&&<ConversationRetryAttempts context={turn.retry_context}/>}
    {fullDetails&&<SavedTurnTrace worldId={worldId} conversationId={conversationId} turnId={turn.turn_id} status={turn.status}/>}

   </article>;return historical?<details key={turn.turn_id}><summary>Earlier attempt of a request with a later response</summary>{content}</details>:content;});
});

function SavedTurnTrace({worldId,conversationId,turnId,status}:{worldId:string;conversationId:string;turnId:string;status:string}){
 const [open,setOpen]=useState(false);
 const lifecycle=conversationLifecycles.find(value=>value===status);
 const view=<details onToggle={event=>setOpen(event.currentTarget.open)}><summary>Trace</summary>
  {open&&(lifecycle?<BuddyContextTraceLoader enabled worldId={worldId} conversationId={conversationId} turnId={turnId}/>
   :<p role="alert">This saved turn has an unsupported status. Its trace cannot be inspected.</p>)}
 </details>;
 return lifecycle?<BuddyTurnInspection worldId={worldId} conversationId={conversationId} turnId={turnId} lifecycle={lifecycle}>{view}{lifecycle!=='accepted'&&lifecycle!=='running'&&<BuddyInlineRetrieval worldId={worldId} conversationId={conversationId} turnId={turnId}/>}</BuddyTurnInspection>:view;
}


const conversationRows = {
 id: (item:ConversationSummary) => item.conversation_id,
 label: (item:ConversationSummary) => item.title,
};
