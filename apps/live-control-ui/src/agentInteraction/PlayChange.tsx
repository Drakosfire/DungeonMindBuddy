import {playFieldKey,watchDocumentReceipts} from "./documentReceipt";
import {useEffect,useState} from "react";
import {getWorldPlayRun} from "../api/liveApi";
import type {SavedPlayEdit} from "../api/types";
import {readSessionReview} from "../playSurface/review/sessionReviewApi";

async function read(world:string, link:SavedPlayEdit) {
  if (link.field==="scene_note" && link.scene_id) {
    const run=await getWorldPlayRun(link.run_id,world);
    return {revision:run.run_revision, text:run.progress.notes_by_element_id[link.scene_id]};
  }
  const {review}=await readSessionReview(link.run_id,world);
  return review?.status==="ended" ? {revision:review.revision,text:review.final_thoughts} : null;
}

export function fieldKey(link:SavedPlayEdit) {
  return playFieldKey(link.run_id,link.field,link.scene_id);
}

/** A read-only view keeps the GM in the current conversation and never activates a Run. */
export function PlayChange({world,link}:{world:string;link:SavedPlayEdit}) {
  const [generation,refresh]=useState(0);
  const id=fieldKey(link);
  useEffect(()=>watchDocumentReceipts(world,id,()=>refresh(n=>n+1)),[world,id]);
  return <Snapshot key={generation} world={world} link={link}/>;
}

function Snapshot({world,link}:{world:string;link:SavedPlayEdit}) {
  const [open,setOpen]=useState(false);
  const [result,setResult]=useState<Awaited<ReturnType<typeof read>>|undefined>();
  const revision=link.field==="scene_note"?link.run_revision:link.review_revision;
  const label=link.scene_id?"Scene notes · "+link.scene_id:"Closing reflections";
  async function show(){
    if(open){setOpen(false);return;}
    setResult(undefined);
    setOpen(true);
    const saved=await read(world,link).catch(()=>null);
    setResult(saved && saved.revision>=revision && typeof saved.text==="string"?saved:null);
  }
  return <div>
    <button type="button" onClick={show} aria-expanded={open} disabled={open && result===undefined}>
      {open?"Hide change":"Show change"}
    </button>
    {open && <section aria-label={label}>
      <strong>{label}</strong>
      {result===undefined?<p role="status">Loading saved text…</p>:!result?
        <p role="alert">This saved field is unavailable.</p>:<>
          {result.revision>revision && <p>Showing the latest saved text at revision {result.revision}. Buddy edited revision {revision}.</p>}
          <p style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{result.text}</p>
        </>}
    </section>}
  </div>;
}
