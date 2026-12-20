import {useEffect,useRef,useState} from 'react';
import {readRetryAttempts,type TurnRetryContext} from '../api/conversationRetryApi';
import type {LibraryTurn} from '../api/conversationLibraryApi';
import {BuddyTurnInspection} from '../planSurface/components/BuddyTurnInspection';
import {BuddyContextTraceLoader} from '../planSurface/components/BuddyContextTraceLoader';

type AttemptIdentity = Pick<TurnRetryContext,'world_id'|'conversation_id'|'turn_id'|'root_id'|'ordinal'>;

/** Read-only previous physical attempts; a preview is never a new execution control. */
export function ConversationRetryAttempts({context}:{context:AttemptIdentity}){
 const key=JSON.stringify([context.world_id,context.conversation_id,context.turn_id,context.root_id,context.ordinal]);
 const current=useRef(key);current.current=key;
 const activeRequest=useRef<AbortController|null>(null);
 const [rows,setRows]=useState<LibraryTurn[]>([]),[cursor,setCursor]=useState<number|null>(null);
 const [expanded,setExpanded]=useState(false);
 const [loading,setLoading]=useState(false),[error,setError]=useState('');
 const loaded=useRef(false),busy=useRef(false);
 useEffect(()=>{current.current=key;loaded.current=false;busy.current=false;setRows([]);setCursor(null);setError('');setLoading(false);return()=>{current.current='';activeRequest.current?.abort();activeRequest.current=null;};},[key]);
 async function load(older=false){
  if(busy.current||!older&&loaded.current)return;
  const owner=key;busy.current=true;setLoading(true);setError('');
  const request=new AbortController();
  activeRequest.current=request;
  const ownsRequest=()=>current.current===owner&&activeRequest.current===request;
  try{
   const page=await readRetryAttempts(context.world_id,context.conversation_id,context.turn_id,older?cursor??undefined:undefined,request.signal);
   if(!ownsRequest())return;
   if(page.turns.some(t=>!['failed','interrupted'].includes(t.status)||!t.retry_context||t.retry_context.root_id!==context.root_id||t.retry_context.ordinal>=context.ordinal))throw new Error('Earlier attempts differ from this request.');
   setRows(prior=>older?[...page.turns,...prior]:page.turns);setCursor(page.next_before_sequence);loaded.current=true;
  } catch {
   // A failed inspection can contain raw transport or validation details.
   if(ownsRequest()) setError('Buddy couldn’t load previous attempts for this message.');
  }
  finally{if(ownsRequest()){activeRequest.current=null;busy.current=false;setLoading(false);}}
 }
 if(!context.ordinal)return null;
 return <details onToggle={event=>{
  const open=event.currentTarget.open;
  setExpanded(open);
  if(open) void load();
  else if(activeRequest.current) {
   activeRequest.current.abort();
   activeRequest.current=null;
   busy.current=false;
   setLoading(false);
  }
 }}><summary>Previous attempts · {context.ordinal}</summary>
  {loading&&<p role="status">Loading previous attempts…</p>}
  {error&&<p role="alert">{error}<button type="button" disabled={loading} onClick={()=>void load()}>Reload previous attempts</button></p>}
  {cursor!==null&&<button type="button" disabled={loading} onClick={()=>void load(true)}>Earlier attempts</button>}
  {expanded && rows.map(turn=><article key={turn.turn_id}><h4>Attempt {(turn.retry_context?.ordinal??0)+1} · {turn.status}</h4>
   {turn.assistant_text&&<p>{turn.assistant_text}</p>}
   <AttemptTrace context={context} turnId={turn.turn_id} lifecycle={turn.status==='failed'?'failed':'interrupted'}/>
  </article>)}
 </details>;
}
function AttemptTrace({context,turnId,lifecycle}:{context:AttemptIdentity;turnId:string;lifecycle:'failed'|'interrupted'}){
 const [open,setOpen]=useState(false);
 return <details onToggle={e=>setOpen(e.currentTarget.open)}><summary>Trace</summary>{open&&<BuddyTurnInspection worldId={context.world_id} conversationId={context.conversation_id} turnId={turnId} lifecycle={lifecycle}><BuddyContextTraceLoader enabled worldId={context.world_id} conversationId={context.conversation_id} turnId={turnId}/></BuddyTurnInspection>}</details>;
}
