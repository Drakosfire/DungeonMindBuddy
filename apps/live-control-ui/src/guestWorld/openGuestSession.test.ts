// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { openGuestSession } from "./openGuestSession";

afterEach(() => vi.unstubAllGlobals());

it("keeps concurrent guest openings on the same replacement session", async () => {
  let tail: Promise<unknown> = Promise.resolve();
  const request = vi.fn((_key: string, _options: unknown, task: () => Promise<Response>) => {
    const result = tail.then(task);
    tail = result;
    return result;
  });
  vi.stubGlobal("navigator", { locks: { request } });
  let active = false;
  let allocated = 0;
  const fetcher = vi.fn(async (path: string) => {
    if (path.endsWith("restart_expired=1")) {
      if (active) return Response.json({ code: "session_still_active" }, { status: 409 });
      active = true;
      allocated += 1;
    }
    return active ? Response.json({ csrf_token: "shared-csrf" })
      : Response.json({ code: "session_expired" }, { status: 401 });
  });
  const opened = await Promise.all([openGuestSession(fetcher, {}, true), openGuestSession(fetcher, {}, true)]);
  expect(request).toHaveBeenCalledTimes(2);
  expect(allocated).toBe(1);
  expect(await Promise.all(opened.map(result => result.json()))).toEqual([
    { csrf_token: "shared-csrf" }, { csrf_token: "shared-csrf" },
  ]);
});
