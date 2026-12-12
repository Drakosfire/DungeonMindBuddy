import { describe, expect, it } from "vitest";

import {
  fixturePlanSessionDescriptor,
  FIXTURE_DOC_ID,
  NoActivePlanningDocumentsError,
  UnsupportedPlanningDocumentKindError,
  workspaceRecordToPlanDocumentDescriptor,
  fixtureWorkspaceDocumentRecord,
} from "./planSessionDescriptor";

describe("planSessionDescriptor", () => {
  it("maps registry records to opaque plan document descriptors", () => {
    const record = fixtureWorkspaceDocumentRecord();
    const document = workspaceRecordToPlanDocumentDescriptor(record);
    expect(document.documentId).toBe(FIXTURE_DOC_ID);
    expect(document.title).toBe("C2 Session 23 Prep");
    expect(document.status).toBe("active");
    expect(document.contentStatus).toBe("draft");
    expect(document.targetRelpath).toBe(
      "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Prep/Session 23 Prep.md",
    );
  });

  it("rejects source documents in the fixture adapter", () => {
    const record = { ...fixtureWorkspaceDocumentRecord(), kind: "worldbuilding_source" as const };
    expect(() => workspaceRecordToPlanDocumentDescriptor(record)).toThrow(UnsupportedPlanningDocumentKindError);
  });

  it("provides a reusable fixture session descriptor", () => {
    const sessionDescriptor = fixturePlanSessionDescriptor();
    expect(sessionDescriptor.planningDocument.documentId).toBe(FIXTURE_DOC_ID);
  });
});

describe("NoActivePlanningDocumentsError", () => {
  it("names the error class for empty active Plan lists", () => {
    const error = new NoActivePlanningDocumentsError("longmont-c2");
    expect(error.name).toBe("NoActivePlanningDocumentsError");
    expect(error.message).toContain("longmont-c2");
  });
});
