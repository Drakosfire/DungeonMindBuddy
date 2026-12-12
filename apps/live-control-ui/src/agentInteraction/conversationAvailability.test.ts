import { describe, expect, it } from "vitest";
import { conversationAvailability as decide } from "./conversationAvailability";

const plan = {kind: "plan", scopeMatches: true, saving: false, reviewing: false,
  staleQuestion: false, action: "question", editTargetReady: false} as const;
const ready = {world: "w", verifiedWorld: "w", surface: plan, switching: false,
  running: false, recovering: false, history: "ready"} as const;

describe("conversation availability", () => {
  it("admits an authorized World independently of editor readiness", () => {
    const surface = {kind:"world", authorized:true} as const;
    expect(decide({...ready, surface}).sendReady).toBe(true);
    expect(decide({...ready, surface, verifiedWorld:"other"}).sendReady).toBe(false);
    expect(decide({...ready, surface:{...surface,authorized:false}}).sendReady).toBe(false);
    expect(decide({...ready, surface, recovering:true}).sendReady).toBe(false);
  });

  it.each(["build", "play"] as const)("requires the admitted %s target in the active World", kind => {
    const surface = {kind, workWorld: "w", preparing: false};
    expect(decide({...ready, surface}).sendReady).toBe(true);
    for (const workWorld of [undefined, "other"])
      expect(decide({...ready, surface: {...surface, workWorld}}).blocked).toBe("work");
    expect(decide({...ready, surface: {...surface, preparing: true}}).blocked).toBe("running");
  });

  it("keeps a World change, recovery or history failure from sending stale work", () => {
    for (const verifiedWorld of [null, "other"])
      expect(decide({...ready, verifiedWorld}).blocked).toBe("world");
    expect(decide({...ready, recovering: true}).blocked).toBe("recovery");
    expect(decide({...ready, history: "failed"}).blocked).toBe("historyError");
    expect(decide({...ready, history: "loading"}).blocked).toBe("history");
    expect(decide({...ready, switching: true}).sendReady).toBe(false);
    expect(decide({...ready, running: true}).blocked).toBe("running");
  });

  it("distinguishes a Plan question from a targeted edit without reading the editor", () => {
    expect(decide(ready).sendReady).toBe(true);
    for (const change of [{scopeMatches:false},{saving:true},{reviewing:true},{staleQuestion:true}])
      expect(decide({...ready, surface:{...plan, ...change}}).sendReady).toBe(false);
    const write = {...plan, action:"write", editTargetReady:true} as const;
    expect(decide({...ready, surface:write}).sendReady).toBe(true);
    expect(decide({...ready, surface:{...write, staleQuestion:true}}).sendReady).toBe(false);
    expect(decide({...ready, surface:write, history:"failed"}).sendReady).toBe(false);
    const proposal = {...plan, action: "continue"} as const;
    expect(decide({...ready, surface:proposal}).sendReady).toBe(false);
    const decision = decide({...ready, surface:{...proposal, staleQuestion:true, editTargetReady:true}});
    expect(decision.sendReady).toBe(true);
    expect(decision.questionReady).toBe(false);
    expect(decide({...ready, history: "loading", surface:{...proposal, editTargetReady:true}}))
      .toMatchObject({sendReady:true, questionReady:false});
  });
});
