import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {placementOptions} from './combatApi';
import './encounterTime.css';

type Pin={native_world_id:string;binding_version:number;graph_revision:string};
type Named={id:string;campaign:string;label:string};
export type Options=Pin&{timelines:Record<string,string>;events:(Named&{session:number;witness:string})[];locations:Named[]};
export type Position=Pin&{campaign:string;session:number;event:string|null;location:string|null;
  relation:'session'|'during'|'after'|'start'|'end';prior:{campaign:string;through:number}|null};
export type Placement=Position&{timeline:string;label:string|null;place:string|null;witness:string|null;prior_timeline:string|null};

type Props={world:string;value?:Position|null;disabled?:boolean;prompt?:string;
  onChange:(position:Position)=>void|Promise<void>};

export function EncounterTime(props:Props){
  const [open,setOpen]=useState(false);
  const p=props.value;
  return <>
    <button type="button" className="combat-time" disabled={props.disabled} aria-haspopup="dialog"
      title={p?'Event and fictional time':'Place in fictional time'} onClick={()=>setOpen(true)}>
      {p?p.campaign+' · S'+p.session:props.prompt??'Place in time'}
    </button>
    {open&&createPortal(<TimeDialog key={props.world} {...props} close={()=>setOpen(false)}/>,document.body)}
  </>;
}

function TimeDialog({world,value,disabled,close,onChange}:Props&{close:()=>void}){
  const ref=useRef<HTMLDialogElement>(null);
  const [data,setData]=useState<Options>();
  const [attempt,retry]=useState(0);
  const [error,warn]=useState('');
  const [working,wait]=useState(false);
  const [campaign,select]=useState(value?.campaign??'');
  const [session,at]=useState(value?String(value.session):'');
  const [relation,position]=useState<Position['relation']>(value?.relation??'session');
  const [event,choose]=useState(value?.event??'');
  const [location,locate]=useState(value?.location??'');
  const [prior,continueFrom]=useState(value?.prior?.campaign??'');
  const [through,cut]=useState(value?.prior?String(value.prior.through):'');
  useEffect(()=>{
    const dialog=ref.current!;
    dialog.showModal();
    return ()=>dialog.close();
  },[]);
  useEffect(()=>{
    let active=true;
    warn('');setData(undefined);
    placementOptions(world).then(d=>{
      if(!active)return;
      setData(d);
      const names=Object.keys(d.timelines);
      if(!campaign&&names.length===1)select(names[0]);
    }).catch(e=>{if(active)warn(String(e));});
    return ()=>{active=false;};
  },[world,attempt]);
  const campaigns=Object.keys(data?.timelines??{});
  const relative=relation==='during'||relation==='after';
  const events=data?.events.filter(e=>e.campaign===campaign&&e.session===Number(session))??[];
  const places=data?.locations.filter(l=>!l.campaign||l.campaign===campaign)??[];
  const valid=!!data&&campaigns.includes(campaign)&&!!session&&(!relative||events.some(e=>e.id===event))
    &&(!location||places.some(l=>l.id===location))&&(!prior||(prior!==campaign&&campaigns.includes(prior)&&!!through));
  return <dialog ref={ref} className="combat-moment" aria-label="Event and fictional time"
    onCancel={e=>{e.preventDefault();if(!working)close();}}>
    <form onSubmit={async e=>{
      e.preventDefault();
      if(!data||!valid||working||disabled)return;
      const {native_world_id,binding_version,graph_revision}=data;
      wait(true);warn('');
      try{
        await onChange({native_world_id,binding_version,graph_revision,campaign,session:Number(session),
          relation,event:relative?event:null,location:location||null,prior:prior?{campaign:prior,through:Number(through)}:null});
        close();
      }catch(e){warn(String(e));wait(false);}
    }}>
      <header><strong>Event &amp; fictional time</strong>
        <button type="button" aria-label="Close" disabled={working} onClick={close}>×</button></header>
      {!data&&!error&&<p role="status">Reading World timelines…</p>}
      {error&&<p role="alert">{error} <button type="button" onClick={()=>retry(x=>x+1)}>Retry</button></p>}
      {data&&(!campaigns.length?<p>No campaign timeline is available in this World.</p>:<>
        <fieldset disabled={working}>
          <div className="when-pair">
            <label>Campaign<select required value={campaign} onChange={e=>{
              select(e.target.value);at('');choose('');locate('');continueFrom('');cut('');
            }}><option value="">Choose timeline</option>{campaigns.map(c=><option key={c}>{c}</option>)}</select></label>
            <label>Session<input type="number" required min="1" max="9999" value={session}
              onChange={e=>{at(e.target.value);choose('');}}/></label>
          </div>
          <label>When<select value={relation} onChange={e=>position(e.target.value as Position['relation'])}>
            <option value="session">During session · exact time unknown</option>
            <option value="start">Start of session</option><option value="during">During an event</option>
            <option value="after">After an event</option><option value="end">End of session</option>
          </select></label>
          {relative&&<label>Event<select value={event} required onChange={e=>choose(e.target.value)}>
            <option value="">{events.length?'Choose event':'No placed events in this session'}</option>
            {events.map(e=><option key={e.id} value={e.id}>{e.label}</option>)}
          </select></label>}
          <label>Location<select value={location} onChange={e=>locate(e.target.value)}>
            <option value="">Unspecified</option>
            {places.sort((a,b)=>a.label.localeCompare(b.label)).map(l=>
              <option key={l.campaign+l.id} value={l.id}>{l.label}{!l.campaign?' · World':''}</option>)}
          </select></label>
          {(campaigns.length>1||prior)&&<details open={!!value?.prior||undefined}>
            <summary>Earlier inventory{prior?' · '+prior+' through S'+through:''}</summary>
            <p>Use only for a continuing campaign. Later reports take priority.</p>
            <div className="when-pair">
              <label>Continue from<select value={prior} onChange={e=>{continueFrom(e.target.value);cut('');}}>
                <option value="">No prior campaign</option>
                {campaigns.filter(c=>c!==campaign).map(c=><option key={c}>{c}</option>)}
              </select></label>
              {prior&&<label>Through session<input type="number" min="1" max="9999" required value={through} onChange={e=>cut(e.target.value)}/></label>}
            </div>
          </details>}
          {(!valid&&value)&&<small>Review this position against the current timeline.</small>}
        </fieldset>
        <footer><button type="button" onClick={close} disabled={working}>Cancel</button>
          <button className="when-apply" disabled={disabled||!valid||working}>{working?'Placing…':'Set time'}</button></footer>
      </>)}
    </form>
  </dialog>;
}
