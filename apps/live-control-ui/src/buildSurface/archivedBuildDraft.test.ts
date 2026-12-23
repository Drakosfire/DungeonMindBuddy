import { afterEach, expect, it } from "vitest";
import type { WorkspaceDocumentSnapshot } from "../api/types";
import { buildInitialWorkspaceDocumentLocalState, workspaceDocumentStorageKey, protectedLayoutDraftKey } from "../tiptap/state/tiptapLocalState";
import { buildPageStorage } from "./buildStudioActions";
import { archivedBuildDraft } from "./archivedBuildDraft";

const sha = "a".repeat(64);
const snapshot = { loaded_revision: 5, content_sha256: sha, committed_content_sha256: sha,
  record: { world_id:"w", document_id:"doc", status:"discarded", content_status:"committed",
    kind:"worldbuilding_source", revision:5, require_processing_intent:true } } as WorkspaceDocumentSnapshot;
const draft = { ...buildInitialWorkspaceDocumentLocalState({documentId:"doc", title:"A", campaignId:null,
  surface:"build", kind:"worldbuilding_source", targetSession:null, baseRevision:4, baseContentSha256:sha,
  starterContent:{type:"doc",content:[]}}), dirty:true, exported_markdown_authoritative:true, exported_markdown:"My draft" };
const key = workspaceDocumentStorageKey("doc");
afterEach(() => localStorage.clear());

it("reads only a matching dirty copy without consuming it or crossing accounts", () => {
  const storage = buildPageStorage("owner");
  storage.setItem(key, JSON.stringify(draft));
  expect(archivedBuildDraft(snapshot,"doc","w","owner")).toBe("My draft");
  expect(storage.getItem(key)).toBe(JSON.stringify(draft));
  expect(archivedBuildDraft(snapshot,"doc","w","other")).toBeNull();
  expect(archivedBuildDraft(snapshot,"doc","other","owner")).toBeNull();
  expect(archivedBuildDraft(snapshot,"other","w","owner")).toBeNull();
  expect(archivedBuildDraft({...snapshot,loaded_revision:6},"doc","w","owner")).toBeNull();
  storage.setItem(protectedLayoutDraftKey("doc"),"null");
  expect(archivedBuildDraft(snapshot,"doc","w","owner")).toBeNull();
});
it.each([{dirty:false},{base_revision:3},{document_id:"other"},{base_content_sha256:"stale"}])("rejects %j", change => {
  localStorage.setItem(key,JSON.stringify({...draft,...change}));
  expect(archivedBuildDraft(snapshot,"doc","w",null)).toBeNull();
});
