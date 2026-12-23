import {useState} from 'react';
import type {Settle} from './LaterRoll';

type Capability={
  light_perception?:Record<string,string>;
  darkness_colors?:string;
  see_in_darkness?:string[];
  see_invisible?:string[];
  visual_illusion_appearance?:string;
  visual_illusion_save?:string;
  discern_true_form?:{requires_seen:boolean;transformation:string;subjects:string[]};
  see_into_plane?:string;
};

function rules(c:Capability){
  return [
    ...Object.entries(c.light_perception??{}).map(([from,to])=>from+' → '+to),
    c.darkness_colors==='shades_of_gray'&&'Only shades of gray in darkness.',
    c.see_in_darkness&&'See in '+c.see_in_darkness.join(' and ')+' darkness.',
    c.see_invisible&&'See invisible '+c.see_invisible.map(s=>s+'s').join(' and ')+'.',
    c.visual_illusion_appearance==='transparent'&&'Visual illusions appear transparent.',
    c.visual_illusion_save==='automatic_success'&&'Automatically succeed on saves against visual illusions.',
    c.discern_true_form&&'Discern the true form of magically transformed creatures and objects you can see.',
    c.see_into_plane==='ethereal'&&'See into the Ethereal Plane.',
  ].filter(Boolean).join(' ');
}

type Props={settle:Settle;recipient:string;name:string};
export function SightCheck({active,...props}:Props&{active:import('./ongoingEffects').OngoingEffect[]}){
  const grants=active.filter(e=>e.sense&&e.target_ids.includes(props.recipient));
  return <Query key={JSON.stringify([props.recipient,grants.map(e=>[e.id,e.sense])])} {...props}/>;
}
function Query({settle,recipient,name}:Props){
  const [feet,setFeet]=useState('');
  const [busy,setBusy]=useState(false);
  const [answer,show]=useState<string[]>([]);
  async function check(){
    setBusy(true);
    show([]);
    try {
      const reply=await settle({sight:recipient,distance_feet:Number(feet)}) as {senses:Capability[]};
      show(reply.senses.length?reply.senses.map(rules):['Outside all active granted ranges.']);
    }catch{show(['Check the saved encounter and try again.']);}
    finally{setBusy(false);}
  }
  return <details>
    <summary>Check sight · {name}</summary>
    <label>Distance (ft) <input type="number" min="0" step="1" disabled={busy} value={feet}
      onChange={e=>{setFeet(e.target.value);show([]);}}/></label>
    <button type="button" disabled={busy||!/^\d+$/.test(feet)||Number(feet)>2147483647}
      onClick={()=>void check()}>{busy?'Checking…':'Check range'}</button>
    <div role="status">{answer.map((text,i)=><p key={i}>{text}</p>)}</div>
  </details>;
}
