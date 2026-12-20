import {useEffect,useRef,useState} from 'react';
import {readRetryAttempts,type TurnRetryContext} from '../api/conversationRetryApi';
import type {LibraryTurn, LibraryTurns} from '../api/conversationLibraryApi';
import {BuddyTurnInspection} from '../planSurface/components/BuddyTurnInspection';
import {BuddyContextTraceLoader} from '../planSurface/components/BuddyContextTraceLoader';

type AttemptIdentity = Pick<TurnRetryContext,'world_id'|'conversation_id'|'turn_id'|'root_id'|'ordinal'|'predecessor_id'>;

// The API verifies the World, conversation and sequence within a page.
// Walk backwards from the selected turn (or the first loaded attempt) so
// a valid-looking row cannot splice a different branch into this history.
function followsChain(page:LibraryTurns, child:AttemptIdentity, loaded:LibraryTurn[]) {
 if(!page.turns.length) return false;
 const seen=new Set(loaded.map(row=>row.turn_id));
 seen.add(child.turn_id);
 let next=child;
 for(let i=page.turns.length-1;i>=0;i--){
  const row=page.turns[i], edge=row.retry_context;
  if(!edge || seen.has(row.turn_id) || !['failed','interrupted'].includes(row.status)
    || edge.root_id!==next.root_id || edge.ordinal+1!==next.ordinal
    || row.turn_id!==next.predecessor_id || edge.successor_id!==next.turn_id) return false;
  seen.add(row.turn_id);
  next=edge;
 }
 return next.ordinal===0 ? page.next_before_sequence===null && next.turn_id===next.root_id
   : page.next_before_sequence!==null && !!next.predecessor_id && !seen.has(next.predecessor_id);
}


/** Read-only previous physical attempts; a preview is never a new execution control. */
export function ConversationRetryAttempts({context}:{context:AttemptIdentity}){
 const key=JSON.stringify([context.world_id,context.conversation_id,context.turn_id,context.root_id,context.ordinal,context.predecessor_id]);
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
   const child=older ? rows[0]?.retry_context : context;
   if(!child || !followsChain(page,child,rows)) throw new Error('Earlier attempts differ from this request.');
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
  {error&&<p role="alert">{error}<button type="button" disabled={loading} onClick={()=>void load(cursor!==null)}>Reload previous attempts</button></p>}
  {!error&&cursor!==null&&<button type="button" disabled={loading} onClick={()=>void load(true)}>Earlier attempts</button>}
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
