import {apiFetch} from '../api/liveApi';

export type Book = {book:string; edition:string; title:string; examples:string[]; questionLimit?:number};
export type Passage = {id:string; text:string; page:string|null; section:string};
export type Answer = {kind:'answer'; segments:{role?:'ruling'|'clarification'|'example'|'detail';text:string; sources:string[]}[]; passages:Passage[]};
export type Turn = {question:string; answer:Answer};
export type Progress = {kind:'writing'} | {kind:'draft'; text:string};
const digest = (v:unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
const text = (v:unknown, limit:number) => typeof v === 'string' && !!v.trim() && v.length <= limit;

export async function booksFor(world:string,signal:AbortSignal) {
  const {books} = await apiFetch<{books:Book[]}>('/api/live/rules/books?'+new URLSearchParams({world_id:world}),{signal,cache:'no-store'});
  if (!Array.isArray(books) || books.length>257 || books.some(b=>!digest(b.edition) || !text(b.book,96)
    || (b.questionLimit!==undefined && b.questionLimit!==1600) || !text(b.title,256) || !Array.isArray(b.examples) || b.examples.some(q=>!text(q,800)))
    || new Set(books.map(b=>b.edition)).size !== books.length) throw Error('Invalid book catalog');
  return books;
}

export function validAnswer(a:Answer) {
  if (a?.kind !== 'answer' || !Array.isArray(a.segments) || !Array.isArray(a.passages)
    || a.passages.length>20 || a.segments.length>5) return false;
  const ids = new Set(a.passages.map(p=>p.id));
  return ids.size === a.passages.length && a.passages.every(p=>digest(p.id) && text(p.text,16384)
    && typeof p.section==='string' && (p.page===null || text(p.page,64)))
    && a.segments.every(s=>text(s.text,3200) && Array.isArray(s.sources) && s.sources.length>0
      && s.sources.every(id=>ids.has(id)));
}

export class StaleBook extends Error {}

export async function readRuling(response:Response, current:()=>void, progress:(item:Progress)=>void) {
  const stream = response.body?.pipeThrough(new TextDecoderStream()).getReader();
  if (!stream) throw Error('No reply');
  let pending='', size=0;
  try {
    while(true) {
      const part=await stream.read();
      current();
      if (part.done) throw Error('Interrupted reply');
      size+=part.value.length;
      if (size>1500000) throw Error('Oversized reply');
      pending+=part.value;
      const lines=pending.split('\n');
      pending=lines.pop()!;
      for (const line of lines) {
        const item=JSON.parse(line);
        if (item.kind==='changed') throw new StaleBook();
        if (validAnswer(item)) return item as Answer;
        if (item.kind==='writing' || (item.kind==='draft' && typeof item.text==='string')) progress(item);
        else throw Error('Invalid reply');
      }
    }
  } finally {await stream.cancel().catch(()=>{});}
}

export function askBook(world:string, selection:Book, question:string, turns:Turn[], signal:AbortSignal,
  progress:(item:Progress)=>void) {
  const history=turns.filter(t=>t.answer.segments.length).slice(-3).map(t=>({
    question:t.question,answer:t.answer.segments.map(s=>s.text).join(' ').slice(0,8000),
  }));
  return apiFetch<Answer>('/api/live/rules/worlds/'+encodeURIComponent(world)+'/ask',{
    method:'POST',signal,body:JSON.stringify({book:selection.book,edition:selection.edition,question,history}),
  },(response,current)=>readRuling(response,current,progress));
}
