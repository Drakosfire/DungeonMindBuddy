import { afterEach, expect, it, vi } from "vitest";
import { createReplyProsePaintBuffer } from "./replyProsePaintBuffer";

afterEach(() => vi.unstubAllGlobals());

function paintClock() {
  const frames = new Map<number, FrameRequestCallback>();
  let nextId = 0;
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
    frames.set(++nextId, callback);
    return nextId;
  });
  vi.stubGlobal("cancelAnimationFrame", (id: number) => frames.delete(id));
  return {
    frames,
    paint() {
      const pending = [...frames.values()];
      frames.clear();
      for (const callback of pending) callback(0);
    },
  };
}

it("publishes the first readable text promptly and combines rapid deltas before each paint", () => {
  const clock = paintClock();
  const publish = vi.fn();
  const buffer = createReplyProsePaintBuffer(publish);
  buffer.append({ text: " ", sequence: 1 });
  expect(publish).not.toHaveBeenCalled();
  buffer.append({ text: "First words", sequence: 2 });
  expect(publish).toHaveBeenCalledExactlyOnceWith({ text: " First words", sequence: 2 });
  for (let i = 3; i <= 12; i++) buffer.append({ text: String(i) + " ", sequence: i });
  expect(clock.frames.size).toBe(1);
  expect(publish).toHaveBeenCalledTimes(1);
  clock.paint();
  expect(publish).toHaveBeenNthCalledWith(2, { text: "3 4 5 6 7 8 9 10 11 12 ", sequence: 12 });
});

it.each([true, false])("closes a queued frame with keepPreview=%s", keepPreview => {
  const clock = paintClock();
  const publish = vi.fn();
  const buffer = createReplyProsePaintBuffer(publish);
  buffer.append({ text: "First", sequence: 1 });
  buffer.append({ text: " second", sequence: 2 });
  buffer.close(keepPreview);
  buffer.append({ text: " ignored", sequence: 3 });
  clock.paint();
  expect(clock.frames.size).toBe(0);
  expect(publish).toHaveBeenCalledTimes(keepPreview ? 2 : 1);
  if (keepPreview) expect(publish).toHaveBeenLastCalledWith({ text: " second", sequence: 2 });
});
