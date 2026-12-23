import {expect, it, vi} from "vitest";
import {apiFetch} from "./liveTransport";
import {citationHref, hashText} from "./citedPage";

vi.mock("./liveTransport", () => ({apiFetch: vi.fn()}));

it("pins the exact byte offset when repeated text follows Unicode", async () => {
  const body = "é sea sea";
  const digest = await hashText(body);
  const page = {world: "one", page: "id", revision: 1, body};
  vi.mocked(apiFetch).mockResolvedValue(page);
  const pin = {world: "one", source: "srev:" + "a".repeat(64), digest};
  expect(await citationHref(pin, "sea")).toBeNull();
  const href = await citationHref({...pin, start: 7}, "sea");
  expect(href).toContain("start=7&end=10");
  expect(await citationHref({...pin, start: 6}, "sea")).toBeNull();
  expect(await citationHref({...pin, world: "two"}, "é")).toBeNull();
  expect(await citationHref({...pin, digest: "0".repeat(64)}, "é")).toBeNull();
});
