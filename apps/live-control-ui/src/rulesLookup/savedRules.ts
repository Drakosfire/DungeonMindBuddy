import {useEffect,useState,useMemo} from 'react';
import {validAnswer,type Turn} from './lawyerApi';

export type SavedRule = {key:string; turn:Turn; saved:number};

// Passage IDs already bind the complete text, locator and edition.
const identity=(turn:Turn)=>JSON.stringify([turn.question,turn.answer.segments]);

function list(prefix:string) {
  const rows:SavedRule[]=[];
  for(let i=0;i<localStorage.length;i++){
    const key=localStorage.key(i);
    if(!key?.startsWith(prefix))continue;
    try {
      const {turn,saved}=JSON.parse(localStorage.getItem(key)??'null');
      if(Number.isSafeInteger(saved)&&typeof turn.question==='string'
        &&validAnswer(turn.answer)&&turn.answer.segments.length)rows.push({key,turn,saved});
    } catch { /* Leave unreadable entries untouched. */ }
  }
  return rows.sort((a,b)=>b.saved-a.saved);
}

export function useSavedRules(scope:string) {
  const prefix='saved-rule:'+scope+':';
  const [rows,setRows]=useState<SavedRule[]>([]);
  const [error,setError]=useState('');
  useEffect(()=>{
    function refresh(e?:StorageEvent){
      if(e?.key&&!e.key.startsWith(prefix))return;
      try {setRows(list(prefix));setError('')}
      catch {setError('Saved rules are unavailable in this browser.')}
    }
    refresh();
    window.addEventListener('storage',refresh);
    return ()=>window.removeEventListener('storage',refresh);
  },[prefix]);
  const identities=useMemo(()=>new Set(rows.map(r=>identity(r.turn))),[rows]);
  function save(turn:Turn){
    try{
      const current=list(prefix);
      if(!current.some(r=>identity(r.turn)===identity(turn))){
        localStorage.setItem(prefix+crypto.randomUUID(),JSON.stringify({saved:Date.now(),turn}));
      }
      setRows(list(prefix));setError('');
    }catch{setError('Couldn’t save this rule. Check browser storage and try again.')}
  }
  function remove(key:string){
    if(!key.startsWith(prefix))return;
    try{localStorage.removeItem(key);setRows(list(prefix));setError('')}
    catch{setError('Couldn’t remove this rule. Check browser storage.')}
  }
  return {rows,save,remove,error,has:(turn:Turn)=>identities.has(identity(turn))};
}
