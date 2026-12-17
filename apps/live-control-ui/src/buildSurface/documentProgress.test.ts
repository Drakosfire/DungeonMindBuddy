import {expect, it} from "vitest";
import type {DocumentReceipts,Receipt} from "../api/documentReceipts";
import {documentProgress} from "./documentProgress";

const basis = {worldId:"world",documentId:"page",revision:7,digest:"a".repeat(64)};
const start = "2026-12-17T16:00:00Z";
const current:Receipt = {source:"requested",revision:7,content_sha256:basis.digest,session:31,
  campaign_id:"winter",state:"processing",attempt_state:"reading",operation_id:"op",refresh_pending:true,
  progress:{version:1,scheduled_at:start,completed_at:null},updated_at:start,
  run_id:null,source_artifact_id:null,extraction:"unknown",publication:"unknown",support:"unknown",counts:null};
function snapshot(changes:Partial<Receipt>={}):DocumentReceipts {
  const item = {...current,...changes};
  return {world_id:"world",document_id:"page",revision:7,content_sha256:basis.digest,state:item.state,
    current:item,history:[],blockers:[]};
}
it("uses the same durable start after missed states, reload and finished holds",()=>{
  const active = documentProgress(snapshot(),basis)!;
  expect(active.phase).toBe("reading");
  expect(active.elapsedMs(Date.parse(start)+9000)).toBe(9000);
  expect(active.evidence).toBeNull();
  const result = snapshot({state:"partial",attempt_state:"finished",refresh_pending:false,
    extraction:"reviewable",run_id:"run",source_artifact_id:"source",
    progress:{version:1,scheduled_at:start,completed_at:"2026-12-17T16:00:10Z"}});
  const final = documentProgress(result,basis)!;
  expect(final.phase).toBe("settled");
  expect(final.elapsedMs(Date.parse(start)+25000)).toBe(10000);
  expect(final.evidence).toEqual({run:"run",source:"source",campaign:"winter",session:31});
  expect(documentProgress({...result,current:{...result.current!,refresh_pending:true}},basis)?.phase).toBe("unknown");
});
it("drops wrong scopes, old edits and invalid times",()=>{
  for(const change of [{worldId:"other"},{documentId:"other"},{revision:8},{digest:"b".repeat(64)}]){
    expect(documentProgress(snapshot(),{...basis,...change})).toBeNull();
  }
  expect(documentProgress(snapshot({progress:null}),basis)).toBeNull();
  expect(documentProgress(snapshot({progress:{version:1,scheduled_at:start,completed_at:"invalid"}}),basis)).toBeNull();
  expect(documentProgress(snapshot({state:"interrupted"}),basis)?.elapsedMs(Date.now())).toBeNull();
});
it("exposes a verified preview before publication starts without implying a write",()=>{
  const preview = {state:"reconciling",extraction:"reviewable",run_id:"run",source_artifact_id:"source"} as const;
  const early = documentProgress(snapshot(preview),basis)!;
  expect(early.phase).toBe("reconciling");
  expect(early.evidence?.run).toBe("run");
  const publishing = documentProgress(snapshot({...preview,attempt_state:"publishing"}),basis)!;
  expect(publishing.phase).toBe("publishing");
  expect(publishing.evidence).toEqual(early.evidence);
});
