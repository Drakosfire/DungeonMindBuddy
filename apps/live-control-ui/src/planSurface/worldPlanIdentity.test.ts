import { expect, it, vi } from "vitest";
import { createWorldPlanLocalDraftId, worldPlanWorkObject } from "./worldPlanIdentity";

it("distinguishes World drafts even when UUIDs are unavailable and the clock repeats", () => {
  vi.stubGlobal("crypto", undefined);
  const clock = vi.spyOn(Date, "now").mockReturnValue(123);
  try {
    const id = createWorldPlanLocalDraftId("world-a");
    expect(id).toMatch(/^local-plan:world-a:draft-123:\d+$/);
    expect(createWorldPlanLocalDraftId("world-a")).not.toBe(id);
    const draft = { worldId: "world-a", documentId: null, localDraftId: id };
    expect(worldPlanWorkObject(draft)).toEqual({ kind: "plan-local-draft", id });
    expect(() => worldPlanWorkObject({ ...draft, worldId: "world-b" })).toThrow(/another World/);
    expect(worldPlanWorkObject({ ...draft, documentId: "saved" })).toEqual({ kind: "document", id: "saved" });
  } finally {
    clock.mockRestore();
    vi.unstubAllGlobals();
  }
});
