import {combatNoteKey,playFieldKey,watchDocumentReceipts} from "./documentReceipt";
import {useEffect,useState} from "react";
import {getWorldPlayRun} from "../api/liveApi";
import type {SavedCombatEdit, SavedPlayEdit} from "../api/types";
import {readSessionReview} from "../playSurface/review/sessionReviewApi";

type FieldLink = SavedCombatEdit | SavedPlayEdit;
async function read(world:string, link:FieldLink):Promise<{revision:number;text?:string|null;location?:string}|null> {
  if (link.kind==="combat_note") {
    const {getAnyWorldCombatEncounter}=await import("../combat/combatApi");
    const record=await getAnyWorldCombatEncounter(world,link.encounter_id);
    const rows=record.draft.entities.filter(row=>row.id===link.participant_id);
    if(rows.length!==1 || record.world_id!==world || record.encounter_id!==link.encounter_id ||
       !Number.isSafeInteger(record.revision)) return null;
    return {revision:record.revision,text:rows[0].notes,location:record.draft.title+" · "+rows[0].name};
  }
  if (link.field==="scene_note" && link.scene_id) {
    const run=await getWorldPlayRun(link.run_id,world);
    return {revision:run.run_revision, text:run.progress.notes_by_element_id[link.scene_id]};
  }
  const {review}=await readSessionReview(link.run_id,world);
  return review?.status==="ended" ? {revision:review.revision,text:review.final_thoughts} : null;
}

export function fieldKey(link:FieldLink) {
  if(link.kind==="combat_note") return combatNoteKey(link.encounter_id);
  // All scenes share one run revision. The link still addresses the exact scene.
  return playFieldKey(link.run_id,link.field);
}

/** A read-only view keeps the GM in the current conversation and never activates a Run. */
export function FieldChange({world,link}:{world:string;link:FieldLink}) {
  const [generation,refresh]=useState(0);
  const id=fieldKey(link);
  useEffect(()=>watchDocumentReceipts(world,id,()=>refresh(n=>n+1)),[world,id]);
  return <Snapshot key={generation} world={world} link={link}/>;
}

function Snapshot({world,link}:{world:string;link:FieldLink}) {
  const [open,setOpen]=useState(false);
  const [result,setResult]=useState<Awaited<ReturnType<typeof read>>|undefined>();
  const revision=link.kind==="combat_note"?link.revision:link.field==="scene_note"?link.run_revision:link.review_revision;
  const label=link.kind==="combat_note"?"Participant notes":link.scene_id?"Scene notes · "+link.scene_id:"Closing reflections";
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
          {result.location && <p>{result.location}</p>}
          {result.revision>revision && <p>Showing the latest saved text at revision {result.revision}. Buddy edited revision {revision}.</p>}
          {result.text===""?<p role="status"><em>No saved text.</em></p>:<p style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{result.text}</p>}
        </>}
    </section>}
  </div>;
}
