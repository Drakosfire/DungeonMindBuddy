import {useEffect,useRef,useState} from 'react';
import {collectConversationExport,downloadConversationExport,type ConversationExportFormat} from './conversationExport';
import {libraryNotice} from './conversationLibraryFeedback';

export function ConversationExport({worldId,conversationId}:{worldId:string;conversationId:string}){
 const binding=JSON.stringify([worldId,conversationId]);
 const owner=useRef({binding});if(owner.current.binding!==binding)owner.current={binding};
 const request=useRef<AbortController|null>(null);
 const mounted=useRef(true),busyRef=useRef(false);
 const [busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[error,setError]=useState('');
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 useEffect(()=>{busyRef.current=false;setBusy(false);setNotice('');setError('');return()=>request.current?.abort();},[binding]);
 async function save(format:ConversationExportFormat){
  if(busyRef.current)return;const captured=owner.current;
  const controller=new AbortController();
  request.current=controller;
  const check=()=>{if(!mounted.current||owner.current!==captured)throw new Error('Export selection retired.');};
  busyRef.current=true;setBusy(true);setNotice('');setError('');
  try{const file=await collectConversationExport(worldId,conversationId,format,check,controller.signal);check();downloadConversationExport(file);setNotice('Conversation download prepared.');}
  catch(reason){if(mounted.current&&owner.current===captured)setError(libraryNotice("export",reason));}
  finally{if(request.current===controller)request.current=null;if(mounted.current&&owner.current===captured){busyRef.current=false;setBusy(false);}}
 }
 return <div role="group" aria-label="Export conversation">
  <button type="button" disabled={busy} onClick={()=>void save('readable')}>Export conversation</button>
  <button type="button" disabled={busy} onClick={()=>void save('diagnostic')}>Export with diagnostics</button>
  {busy&&<p role="status">Collecting the full retained conversation…</p>}
  {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
 </div>;
}
