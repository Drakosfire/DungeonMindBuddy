import {afterEach,expect,it,vi} from "vitest";
import {combatSheetRead} from "./combatSheetRead";
import * as access from "../api/liveTransport";

afterEach(()=>{vi.restoreAllMocks();vi.useRealTimers();});

it("waits across an outage, returns the first successful result and stops",async()=>{
  vi.useFakeTimers();
  const read=vi.fn().mockRejectedValueOnce(new TypeError()).mockRejectedValueOnce(new TypeError()).mockResolvedValue("sheet");
  const pending=combatSheetRead(read,()=>true);
  await vi.advanceTimersByTimeAsync(499);
  expect(read).toHaveBeenCalledTimes(1);
  await vi.advanceTimersByTimeAsync(2501);
  expect(await pending).toBe("sheet");
  expect(read).toHaveBeenCalledTimes(3);
});

it("leaves manual recovery after the last attempt",async()=>{
  vi.useFakeTimers();
  const read=vi.fn().mockRejectedValue(new TypeError("offline"));
  const failure=expect(combatSheetRead(read,()=>true)).rejects.toThrow("offline");
  await vi.advanceTimersByTimeAsync(11000);
  await failure;
  expect(read).toHaveBeenCalledTimes(4);
});

it("never reconnects across a change of access",async()=>{
  vi.useFakeTimers();
  const generation=vi.spyOn(access,"getNativeGraphAccessGeneration").mockReturnValue(1);
  const read=vi.fn().mockRejectedValue(new TypeError("offline"));
  const failure=expect(combatSheetRead(read,()=>true)).rejects.toThrow("offline");
  await vi.advanceTimersByTimeAsync(100);
  generation.mockReturnValue(2);
  await vi.advanceTimersByTimeAsync(400);
  await failure;
  expect(read).toHaveBeenCalledTimes(1);
});

it.each([new Error("Forbidden"),new Error("Revision changed"),new SyntaxError("Bad JSON")])(
  "does not retry application errors %s",async error=>{
    const read=vi.fn().mockRejectedValue(error);
    await expect(combatSheetRead(read,()=>true)).rejects.toBe(error);
    expect(read).toHaveBeenCalledTimes(1);
  });
