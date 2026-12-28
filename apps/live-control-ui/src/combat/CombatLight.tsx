import {useEffect, useRef, useState, type FormEvent} from 'react';
import {createPortal} from 'react-dom';
import {readLight} from './combatApi';
import type {CombatEncounterRecord as Saved} from './combatTypes';
import './combatLight.css';

type Source = {
  actor:string; id:string; name:string; feet:number; additional_dim?:number;
  band:string; magical:boolean; session:number;
};
type Answer = {
  ambient:string; perceived:string; gray:boolean;
  perception:null|{check:string; penalty:string; obscurement:string; relies_on:string};
};
export type LightView = {
  status:'illumination'; campaigns:string[]; campaign:string|null; session:number|null;
  lights:Source[]; basis:string; result?:Answer;
};
type Snapshot = {key:string; view:LightView; covered:string[]};

function radius(light:Source) {
  return light.feet+' ft '+light.band+(light.additional_dim?' + '+light.additional_dim+' ft dim':'');
}

async function read(saved:Saved, body:object) {
  const response = await readLight(saved.world_id,saved.encounter_id,saved.revision,
    body);
  if(response.status!=='illumination') throw Error('Reopen the encounter to refresh sight.');
  return response;
}

// Keep host observations local to the loaded encounter and pinned roster.
// Never run a graph read on every turn, keystroke or HP autosave.
export function useCombatLight(saved:Saved|null, blocked:boolean) {
  const [snapshot,store]=useState<Snapshot>();
  const [open,show]=useState<{key:string; actor?:string}>();
  const key=saved?JSON.stringify([saved.world_id,saved.encounter_id,saved.campaign_id,saved.session,
    saved.draft.entities.filter(e=>e.player_sheet).map(e=>[e.id,e.player_sheet,e.waiting_to_enter])]):'';
  const current=snapshot?.key===key?snapshot:undefined;
  const revisionKey=JSON.stringify([key,saved?.revision]);
  useEffect(()=>{
    store(undefined);
    show(undefined);
    if(!saved?.campaign_id||!saved.session||!saved.draft.entities.some(e=>e.player_sheet)) return;
    let alive=true;
    read(saved,{}).then(view=>{
      if(alive) store(previous=>previous??{key,view,covered:[]});
    }).catch(()=>{/* A manual open shows any error and retries at the current revision. */});
    return ()=>{alive=false;};
  },[key]);
  useEffect(()=>{
    if(blocked) show(undefined);
  },[blocked]);
  if(!saved) return {rail:null,row:()=>null,modal:null};
  const actors=saved.draft.entities.filter(e=>!e.waiting_to_enter);
  const visible=!blocked && open?.key===revisionKey;
  return {
    rail:<button type="button" disabled={blocked||!actors.length} title="Light and sight at a point"
      onClick={()=>show({key:revisionKey})}>Sight</button>,
    row:(actor:string)=>{
      const sources=current?.view.lights.filter(s=>s.actor===actor)??[];
      if(!sources.length||blocked) return null;
      const title=sources.map(s=>s.name+' · '+(current?.covered.includes(s.id)?'Covered':radius(s))).join(', ');
      return <button type="button" className="carried-light" title={title} aria-label={'Check sight · '+title}
        onClick={()=>show({key:revisionKey,actor})}>
        {sources.some(s=>!current?.covered.includes(s.id))?'☀':'◐'}</button>;
    },
    modal:visible&&createPortal(<Point key={revisionKey} saved={saved} initial={current}
      actor={open.actor} close={()=>show(undefined)}
      update={(view,covered)=>store(view?{key,view,covered}:undefined)}/>,document.body)
  };
}

function Point({saved,initial,actor,close,update}:{
  saved:Saved;initial?:Snapshot;actor?:string;close:()=>void;
  update:(view:LightView|undefined,covered:string[])=>void;
}) {
  const dialog=useRef<HTMLDialogElement>(null);
  const actors=saved.draft.entities.filter(e=>!e.waiting_to_enter);
  const [campaign,setCampaign]=useState(saved.campaign_id||initial?.view.campaign||'');
  const [session,setSession]=useState(String(saved.session??initial?.view.session??''));
  const [covered,cover]=useState(initial?.covered??[]);
  const [view,setView]=useState<LightView>();
  const [answer,setAnswer]=useState<Answer>();
  const [error,warn]=useState('');
  const [busy,wait]=useState(true);
  const ticket=useRef(0);

  async function query(sample?:object) {
    const id=++ticket.current;
    wait(true); warn(''); setAnswer(undefined);
    try {
      const next=await read(saved,{campaign:campaign||null,session:session?Number(session):null,sample});
      if(ticket.current!==id) return;
      const keep=covered.filter(key=>next.lights.some(s=>s.id===key));
      cover(keep); setView(next); setAnswer(next.result); update(next,keep);
    } catch(e) {
      if(ticket.current!==id) return;
      if(!view&&!saved.campaign_id) setCampaign('');
      warn(e instanceof Error?e.message:'Refresh light sources.'); update(undefined,[]);
    } finally {
      if(ticket.current===id) wait(false);
    }
  }
  useEffect(()=>{
    dialog.current?.showModal();
    void query();
    return ()=>{ticket.current++;};
  },[]);
  const changed=view && ((view.session??null)!==(session?Number(session):null)||
    (view.campaign||'')!==campaign);
  const scoped=!!view?.campaign&&!!view.session;
  const choose=!!view&&!saved.campaign_id&&!!view.campaigns.length;
  function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if(!view||changed||error) return;
    const data=new FormData(e.currentTarget);
    void query({basis:view.basis,observer:data.get('observer'),distance:Number(data.get('distance')),
      ambient:data.get('ambient'),magical_darkness:data.has('dark'),
      distances:Object.fromEntries(view.lights.map(s=>[s.id,covered.includes(s.id)?null:Number(data.get(s.id))]))});
  }
  return <dialog ref={dialog} aria-label="Light and sight" className="combat-light" onCancel={close}>
    <header><strong>Light &amp; sight</strong><button type="button" aria-label="Close sight" onClick={close}>×</button></header>
    <fieldset disabled={busy}>
      <div className="light-line">
        {choose?<label>Campaign<select value={campaign} onChange={e=>{setCampaign(e.target.value);if(!saved.session)setSession("");setAnswer(undefined);}}>
          <option value="">Ambient only</option>{view.campaigns.map(c=><option key={c}>{c}</option>)}
        </select></label>:<small>{campaign||'Ambient only'}{saved.session?' · Session '+saved.session:''}</small>}
        {campaign&&!saved.session&&<label>Session<input type="number" min="1" max="2147483647" value={session}
          onChange={e=>{setSession(e.target.value);setAnswer(undefined);}}/></label>}
        <button type="button" disabled={!!campaign&&!!session&&!saved.session&&(!/^\d+$/.test(session)||Number(session)<1||Number(session)>2147483647)}
          onClick={()=>void query()}>{changed?'Load lights':'Refresh'}</button>
      </div>
      {error&&<div role="alert">{error}</div>}
      {view&&!changed&&!error&&<form onSubmit={submit} onChange={()=>setAnswer(undefined)}>
        <div className="light-line">
          <label>Observer<select name="observer" defaultValue={actor??saved.draft.active_turn_entity_id??actors[0]?.id}>
            {actors.map(e=><option key={e.id} value={e.id}>{e.name}</option>)}
          </select></label>
          <label>To point (ft)<input name="distance" type="number" required min="0" max="2147483647"/></label>
        </div>
        <div className="light-line">
          <label>Ambient<select name="ambient"><option>Darkness</option><option>Dim Light</option><option>Bright Light</option></select></label>
          <label className="light-toggle"><input name="dark" type="checkbox"/> Magical darkness</label>
        </div>
        {!view.lights.length&&<small>{!scoped&&campaign?'Ambient only. Choose a session to include inventory.':
          'No inventory light included. Open a player sheet → Inventory to review carried, exposed lights.'}</small>}
        {view.lights.map(s=><div key={s.id} className="light-source">
          <label className="light-toggle"><input type="checkbox" checked={!covered.includes(s.id)}
            onChange={e=>{
              const next=e.target.checked?covered.filter(k=>k!==s.id):[...covered,s.id];
              cover(next); update(view,next);
            }}/>{s.name} · {actors.find(a=>a.id===s.actor)?.name}</label>
          <div className="light-line"><small>{radius(s)} · {s.magical?'magical':'ordinary'} · S{s.session}</small>
            {covered.includes(s.id)?<small>Covered</small>:<label>To point (ft)<input name={s.id} type="number" min="0" max="2147483647" required/></label>}
          </div>
        </div>)}
        {!!view.lights.length&&<small>Uncheck to cover a source in this tracker until reload. Inventory stays unchanged.</small>}
        <button className="light-check">Check sight</button>
        {answer&&<output><strong>{answer.ambient} → {answer.perceived}{answer.gray?' · Grayscale':''}</strong>
          {answer.perception&&<span>{answer.perception.obscurement} · {answer.perception.penalty} on {answer.perception.check} relying on {answer.perception.relies_on}.</span>}
        </output>}
        <small>Uses ordinary vision and active sense grants. Apply the result at the table.</small>
      </form>}
    </fieldset>
    {busy&&<div role="status">Checking saved evidence…</div>}
  </dialog>;
}
