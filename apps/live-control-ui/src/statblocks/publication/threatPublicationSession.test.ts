import { describe, expect, it } from "vitest";
import { SESSION_SCHEMA, parseThreatPublicationSession, threatPublicationSessionKey } from "./threatPublicationSession";

const DRAFT_ID = "00000000-0000-4000-8000-000000000001";

const pointer = {
  schema: SESSION_SCHEMA,
  draft_id: DRAFT_ID,
  draft_version: 2,
  operation_id: "op-001",
  resolution_id: null,
  proposal_id: null,
  commit_id: null,
  stage: "operation",
  updated_at: "2026-08-04T00:00:00.000Z",
};

describe("retained publication history", () => {
  it("uses the existing storage key and projects only pointer fields", () => {
    expect(threatPublicationSessionKey(DRAFT_ID)).toBe(`dmb.statblock.threat-publication.v1:${DRAFT_ID}`);
    expect(parseThreatPublicationSession({ ...pointer, graph: {}, definition: {} }, DRAFT_ID)).toEqual(pointer);
  });

  it("keeps linked records even when the retained stage is earlier", () => {
    const complete = { ...pointer, resolution_id: "res", proposal_id: "proposal", commit_id: "commit" };
    expect(parseThreatPublicationSession(complete, DRAFT_ID)).toEqual(complete);
  });

  it.each([
    { schema: "unknown" }, { draft_id: "other" }, { draft_id: " " + DRAFT_ID },
    { draft_version: 0 }, { draft_version: 1.5 }, { draft_version: "2" },
    { operation_id: undefined }, { operation_id: "op " }, { updated_at: " " },
    { resolution_id: " " }, { resolution_id: undefined }, { proposal_id: "proposal" },
    { resolution_id: "res", proposal_id: " proposal" }, { commit_id: "commit" },
    { resolution_id: "res", proposal_id: "proposal", commit_id: "commit " },
    { stage: "invalid" }, { stage: "identity" }, { stage: "proposal" }, { stage: "commit" },
  ])("rejects an invalid pointer %j", fields => {
    expect(parseThreatPublicationSession({ ...pointer, ...fields }, DRAFT_ID)).toBeNull();
  });
});
