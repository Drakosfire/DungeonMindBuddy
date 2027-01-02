import {useState} from "react";
import {protect,choices,replay,revise,type Change,type Section} from "./storyEdits";
import type {Chapter} from "./graphPaths";

function read(key:string){
  const raw=localStorage.getItem(key);
  const changes:Change[]=raw===null?[]:JSON.parse(raw);
  if(!Array.isArray(changes))throw new Error("Invalid history");
  return {raw,changes};
}

export function useSceneEdits(chapter:Chapter|undefined,scope?:string){
  const key=chapter && scope ? "buddy-scenes-v1:"+JSON.stringify([scope,chapter.campaign,chapter.session,chapter.source]):"";
  const [message,report]=useState({key:"",text:""});

  const input=chapter?.segments??[];
  let changes:Change[]=[],raw:string|null=null,broken=false;
  if(key)try{({raw,changes}=read(key));}catch{broken=true;}
  const {sections,held}=replay(input,changes);
  function save(change:Change|null){
    if(!key||broken||change&&!revise(sections,change))return;
    try{
      if(localStorage.getItem(key)!==raw){
        report({key,text:"Scene edits changed in another tab. Check the new grouping before editing."});
        return;
      }
      const next=protect(input,change?[...changes,change]:changes.slice(0,-1));
      if(next.length)localStorage.setItem(key,JSON.stringify(next));
      else localStorage.removeItem(key);
      report({key,text:change?"Scene edit saved in this browser.":"Last scene edit undone."});

    }catch{report({key,text:"Could not save this edit in the browser."});}
  }
  return {sections,save,enabled:Boolean(key&&!broken),status:key && <div className="story-tools">
    {changes.length>0 && <button type="button" onClick={()=>save(null)}>Undo last scene edit</button>}
    {held>0 && <small>{held} edits held because the matching group changed.</small>}
    {broken && <small>Saved scene edits unavailable. Showing automatic groups.</small>}
    {message.key===key && <small role="status">{message.text}</small>}
  </div>};
}

export function SceneEditor({section,next,names,save}:{section:Section;next?:Section;names:Map<string,string>;save(change:Change):void}){
  const id=section.id;
  const [before,choose]=useState(section.members[1]??"");
  return <details className="story-editor">
    <summary>Edit scene</summary>
    <p>Applies to this account and browser. Original claims stay unchanged.</p>
    <form className="story-tools" onSubmit={e=>{
      e.preventDefault();
      const form=new FormData(e.currentTarget);
      save({kind:"label",id,title:String(form.get("title")),activity:String(form.get("activity"))});
    }}>
      <input name="title" aria-label="Scene title" placeholder="Scene title" maxLength={120} defaultValue={section.title}/>
      <select name="activity" aria-label="Activity" defaultValue={section.activity}>
        {choices.map(t=><option key={t}>{t}</option>)}
      </select>
      <button type="submit">Save label</button>
    </form>
    {section.members.length>1 && <div className="story-tools">
      <select aria-label="Split before event" value={before} onChange={e=>choose(e.target.value)}>
        {section.members.slice(1).map((k,i)=><option key={k} value={k}>{i+2} · {names.get(k)?.slice(0,90)}</option>)}
      </select>
      <button onClick={()=>save({kind:"split",id,before})}>Split before event</button>
    </div>}
    {next && <button onClick={()=>save({kind:"join",id,next:next.id})}>Merge with next scene · {next.title||next.activity}</button>}
  </details>;
}
