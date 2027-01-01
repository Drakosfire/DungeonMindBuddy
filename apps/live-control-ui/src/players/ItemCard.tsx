import {useEffect,useId,useState,useSyncExternalStore,type ReactNode} from "react";
import {citationHref} from "../api/citedPage";
import {getReadWaveVersion,subscribeReadWave} from "../api/inFlightReads";
import type {InspectionPin} from "../api/nativeGraphInspection";
import {readGraphEvidence} from "../graphLens/nativeObjectEvidence";
import {SourceCitation} from "../planSurface/components/SourceCitation";
import {attribution,compareWeapon,pdf,properties,type Weapon} from "./equipment";
import {Recipient} from "./ItemReference";
import type {Entry} from "./Inventory";
import "../spells/spells.css";

type Report=Entry["history"][number];
type Citation={scope:InspectionPin;assertion:string;id:string;title:string};

function Passage({citation}:{citation:Citation}){
  const [result,show]=useState<{text?:string;image?:string;href?:string}|null>();
  useEffect(()=>{
    let current=true;
    const {scope,assertion,id}=citation;
    void readGraphEvidence(scope,assertion,id).then(async source=>{
      if(!current)return;
      if("pngBase64" in source){show({image:source.pngBase64});return;}
      if(source.evidenceStatus!=="available"||source.evidenceRef!==id||!source.content.trim())throw Error("Source unavailable");
      const text=source.content;
      show({text});
      const href=await citationHref(source.pagePin,text).catch(()=>null);
      if(current&&href)show({text,href});
    }).catch(()=>{if(current)show(null);});
    return ()=>{current=false;};
  },[citation]);
  if(result===undefined)return <small role="status">Opening passage…</small>;
  if(!result)return <small role="status">The original passage is unavailable. Refresh inventory to check again.</small>;
  return <div className="inv-quote">
    {result.image?<img src={"data:image/png;base64,"+result.image} alt="Original evidence"/>:<blockquote>{result.text}</blockquote>}
    {result.href&&<a href={result.href} target="_blank" rel="noreferrer">Open original page</a>}
  </div>;
}

function reportText(h:Report){
  const from=h.from_name===h.subject?"Someone":h.from_name;
  const to=h.to_name===h.target?"an unnamed object":h.to_name;
  return [from,h.relation,to].join(" ");
}

function History({rows,scope,footnote,showReport,gmSession}:{rows:Report[];scope:InspectionPin;footnote:boolean;showReport?:boolean;gmSession?:number}){
  const [selected,select]=useState<Citation>();
  const panel=useId();
  let number=0;
  return <>
    {rows.map(h=>{
      const title=[h.campaign||"World",h.session?"Session "+h.session:"Undated"].join(" · ");
      return <div className={footnote?"inv-footnote":"inv-report"} key={h.assertion}>
        <small className="inv-source-label">{footnote?(h.session?"Session "+h.session:"Undated"):title}{!h.confirmed&&" · Unconfirmed"}{gmSession===h.session&&" · GM note"}</small>
        {!footnote&&reportText(h)}
        {h.refs.map(id=>{
          const active=selected?.id===id&&selected.assertion===h.assertion;
          const label=String(++number);
          return <SourceCitation key={id} title={title} label={"Read source "+label+" · "+title}
            number={label} expanded={active} controls={active?panel:undefined}
            onOpen={()=>select(active?undefined:{scope,assertion:h.assertion,id,title})}/>;
        })}
        {selected?.assertion===h.assertion&&<div id={panel}>
          {footnote&&h.campaign&&<small>{h.campaign}</small>}
          {showReport&&<div>{reportText(h)}</div>}
          <Passage key={selected.id} citation={selected}/>
          <button type="button" onClick={()=>select(undefined)}>Close passage</button>
        </div>}
      </div>;
    })}
  </>;
}

function Page({page}:{page:number}){
  return <a href={pdf+"#page="+page} target="_blank" rel="noreferrer">SRD 5.2.1 · p. {page}</a>;
}

function WeaponRules({weapon}:{weapon:Weapon}){
  return <>
    <div className="spell-prose">{weapon.category} · <b>{weapon.damage}</b></div>
    {weapon.properties!=="—"&&<div>{weapon.properties}</div>}
    <div className="spell-facts">Mastery · {weapon.mastery} (requires unlock) · {weapon.weight} · {weapon.cost}</div>
    <details className="spell-sources">
      <summary>Rules &amp; sources · SRD 5.2.1 comparison</summary>
      Weapons table · <Page page={weapon.page}/>
      {weapon.rules.map(key=><p key={key}><b>{key}</b> · <Page page={properties[key].page}/><br/>{properties[key].text}</p>)}
      <details><summary>Source &amp; license</summary>Weapon rows and rule passages reformatted for this sheet. {attribution}</details>
    </details>
  </>;
}

function Ruling({review,current=false}:{review:Entry["reviews"][number];current?:boolean}){
  const o=review.observation;
  const light=o.light;
  const facts=light&&[
    light.band==="unknown"?"":light.band,
    light.exposure==="unknown"?"":light.exposure,
    light.magical==null?"":light.magical?"magical":"ordinary"
  ].filter(Boolean);
  return <div className={current?"spell-prose":"inv-proof"}>
    {!current&&<small>GM · Session {o.session} · {o.state} {o.quantity??""} {o.place}</small>}
    {light&&<div><b>{light.feet} ft of light</b>{light.additional_dim?" + "+light.additional_dim+" ft dim":""}
      {!!facts?.length&&" · "+facts.join(" · ")}</div>}
    {o.note}
  </div>;
}

export function ItemCard({item,scope,revision,children,sheetQuery,slots}:{slots?:ReactNode;sheetQuery:string;item:Entry;scope:InspectionPin;revision:number;children?:ReactNode}){
  const [open,toggle]=useState(false);
  const wave=useSyncExternalStore(subscribeReadWave,getReadWaveVersion);
  const weapon=open?compareWeapon(item.source,item.weapon??item.name):undefined;
  const single=item.history.length===1?item.history[0]:undefined;
  const name=item.name;
  const last=item.stale?undefined:item.reviews.at(-1);
  const previous=last?item.reviews.slice(0,-1):item.reviews;
  const state=item.uncertain?"Timing unclear":item.stale?"Needs review":item.state==="unknown"&&item.source==="sheet"?"Sheet":item.state;
  return <div className={open?"inv-item spell-entry spell-open":"inv-item spell-entry"}>
    <div className="spell-heading">
      <button type="button" className="spell-name" aria-expanded={open} onClick={()=>toggle(!open)}>
        {open&&<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
          <path d="m3 7 9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5v4"/>
        </svg>}
        <span>{item.quantity!=null&&<b>{item.quantity} × </b>}{name}</span>
        <small>{state}{item.place&&" · "+item.place}</small>
      </button>
    </div>
    <div className="spell-inspection" hidden={!open}>
      {open&&<>
      {single&&!last&&<div className="spell-prose">{reportText(single)}</div>}
      {item.recognition?.attack&&<div className="inv-attack">
        <b>{[item.recognition.attack,item.recognition.mastery].filter(Boolean).join(" · ")}</b>
        {item.recognition.ammo&&<small>Uses {item.recognition.ammo.toLowerCase()}s</small>}
      </div>}
      {item.reference&&<div className="inv-proof">
        <b>{item.reference.title}</b>
        {item.reference.requirement!=="no_header_requirement"&&<span> · Requires attunement{item.reference.requirement==="restricted"?" with prerequisites":""}</span>}
        <Recipient world={scope.managed_world_id} sheetQuery={sheetQuery} choice={item.reference}/>
        <small><Page page={item.reference.pdf_page}/></small>
        {slots}
      </div>}
      {item.reference_changed&&<small>Item reference needs review in Players.</small>}
      {item.hold&&<small>{item.hold}</small>}
      {weapon&&<WeaponRules weapon={weapon}/>}
      {item.source==="sheet"&&<small className="inv-origin">Character sheet · v{revision}</small>}
      {last&&<Ruling review={last} current/>}
      {item.stale&&<p>Evidence changed. Earlier rulings remain in history.</p>}
      {(item.history.length>1||previous.length>0)&&<details className="inv-history">
        <summary>History</summary>
        {!single&&<History key={wave} rows={item.history} scope={scope} footnote={false}/>}
        {previous.map(review=><Ruling key={review.version} review={review}/>)}
      </details>}
      </>}
      <div className="inv-footer">
        {open&&single&&<History key={wave} rows={item.history} scope={scope} footnote showReport={!!last} gmSession={last?.observation.session}/>}
        {item.uncertain&&<small>Check when custody changed. Excluded from Sight.</small>}
        {last&&last.observation.session!==single?.session&&<small>GM · Session {last.observation.session}</small>}
        {item.continued_from&&!item.history.length&&<small>{item.continued_from}</small>}
        {children}
      </div>
    </div>
  </div>;
}
