import {exact} from "./sourcePassageProtocol";

export const sessionSources = {
  scene_note: "Session note",
  closing_reflections: "Closing reflections",
  original_plan: "Original Adventure plan",
  prepared_roster: "Prepared combat roster",
};
type SessionAttribution = {
  kind:"session_record_claim";
  text:string;
  world_id:string;
  title:string;
  ended_at:string;
  source:keyof typeof sessionSources;
};
export type SessionPreview = SessionAttribution & {read_id:string; record_sha256:string; quote_sha256:string};
export type SessionRecordClaim = SessionAttribution & {
  read_event_id:string;
  support:{record_sha256:string; passage:number; visible_chars:number; quote:string};
};

const attribution = ["kind","text","world_id","title","ended_at","source"];
const digest = (v:unknown) => typeof v==="string" && /^[a-f0-9]{64}$/.test(v);
const uuid = (v:unknown) => typeof v==="string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(v);
function matches(v:Record<string,unknown>, world:string) {
  return v.kind==="session_record_claim" && v.world_id===world
    && typeof v.text==="string" && !!v.text.trim() && typeof v.title==="string" && !!v.title.trim()
    && typeof v.source==="string" && Object.prototype.hasOwnProperty.call(sessionSources,v.source)
    && typeof v.ended_at==="string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$/.test(v.ended_at)
    && Number.isFinite(Date.parse(v.ended_at));
}
export function isSessionPreview(v:unknown,world:string):v is SessionPreview {
  return exact(v,[...attribution,"read_id","record_sha256","quote_sha256"]) && matches(v,world)
    && uuid(v.read_id) && digest(v.record_sha256) && digest(v.quote_sha256);
}
export function isSessionRecordClaim(v:unknown,world:string):v is SessionRecordClaim {
  return exact(v,[...attribution,"read_event_id","support"]) && matches(v,world) && uuid(v.read_event_id)
    && exact(v.support,["record_sha256","passage","visible_chars","quote"]) && digest(v.support.record_sha256)
    && Number.isSafeInteger(v.support.passage) && Number(v.support.passage)>=0
    && Number.isSafeInteger(v.support.visible_chars) && Number(v.support.visible_chars)<=12000
    && typeof v.support.quote==="string" && !!v.support.quote.trim() && [...v.support.quote].length<=Number(v.support.visible_chars);
}
