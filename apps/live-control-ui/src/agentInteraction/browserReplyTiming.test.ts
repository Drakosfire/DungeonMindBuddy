import {expect, it, vi} from "vitest";
import {BrowserReplyTiming} from "./browserReplyTiming";

it("restores completed reply timing only for the saved conversation, surface and turn", () => {
  const timing = new BrowserReplyTiming("plan", "private scope", "client", 1);
  timing.mark("context-ready", 50);
  timing.markSaved(101, "saved", "conversation");
  timing.mark("terminal-received", 110);
  timing.mark("reply-validated", 112);
  const play = new BrowserReplyTiming("play", "scope", "next", 1);
  play.markSaved(102, "played", "conversation");
  play.retainBeforePageHide();
  const read = BrowserReplyTiming.completedMarks;
  expect(read("play", "conversation", "played")).toContainEqual({phase: "saved-reply-render", elapsedMs: 101});
  sessionStorage.removeItem("dmb:completed-reply:v1:play");
  expect(read("plan", "conversation", "saved")).toContainEqual({phase: "context-ready", elapsedMs: 49});
  expect(read("plan", "conversation", "saved")).toContainEqual({phase: "saved-reply-render", elapsedMs: 100});
  expect(read("plan", "conversation", "saved")).toContainEqual({phase: "terminal-received", elapsedMs: 109});
  expect(read("plan", "conversation", "saved")).toContainEqual({phase: "reply-validated", elapsedMs: 111});
  expect(read("plan", "other", "saved")).toBeNull();
  expect(read("build", "conversation", "saved")).toBeNull();
  expect(read("plan", "conversation", "different")).toBeNull();
  const key = "dmb:completed-reply:v1:plan";
  expect(sessionStorage.getItem(key)).not.toContain("private scope");
  sessionStorage.setItem(key, "{");
  expect(read("plan", "conversation", "saved")).toBeNull();
  sessionStorage.removeItem(key);
  vi.spyOn(Storage.prototype, "setItem").mockImplementationOnce(() => { throw new Error("quota"); });
  expect(() => new BrowserReplyTiming("plan", "scope", "again", 1).markSaved(102, "again", "conversation")).not.toThrow();
  vi.restoreAllMocks();
});

it("keeps the first completed reply timing only across equivalent row reattachments", () => {
  const timing = new BrowserReplyTiming("plan", "scope", "client", 1);
  const node = document.createElement("div");
  const turn = {
    turn_id: "saved", lifecycle_status: "completed", idempotency_key: "key", assistant_text: "answer",
  } as Parameters<BrowserReplyTiming["sampleSavedFrame"]>[1];
  const clock = vi.spyOn(performance, "now").mockReturnValue(100);
  try {
    timing.sampleSavedFrame(node, turn, "chat", false);
    clock.mockReturnValue(120);
    expect(timing.sampleSavedFrame(node, {...turn}, "chat", true)).toBe(100);
    expect(timing.sampleSavedFrame(document.createElement("div"), turn, "chat", true)).toBe(120);
    for (const change of [{turn_id: "other"}, {idempotency_key: "other"}, {assistant_text: "updated"}]) {
      clock.mockReturnValue(100);
      timing.sampleSavedFrame(node, turn, "chat", false);
      clock.mockReturnValue(120);
      expect(timing.sampleSavedFrame(node, {...turn, ...change}, "chat", true)).toBe(120);
    }
  } finally {
    clock.mockRestore();
  }
});
