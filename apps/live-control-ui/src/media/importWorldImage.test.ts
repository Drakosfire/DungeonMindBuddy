import { expect, it, vi } from "vitest";
import { importWorldImage } from "./importWorldImage";
const fetchImage = vi.hoisted(() => vi.fn());
vi.mock("../api/liveApi", () => ({ authenticatedApiFetch: fetchImage }));

it.each(["import", "import-map"])("posts original bytes to the selected World %s route", async route => {
  const file = new File(["sample"], "private.png");
  const signal = new AbortController().signal;
  fetchImage.mockResolvedValueOnce({response: Response.json({asset_id: "asset"})});
  await expect(importWorldImage("my world", file, route === "import-map", signal)).resolves.toEqual({asset_id: "asset"});
  expect(fetchImage).toHaveBeenLastCalledWith("/api/live/media/images/worlds/my%20world/" + route, {method: "POST", body: file, signal});
});

it("rejects oversized files before transport", async () => {
  fetchImage.mockClear();
  const file = new File([new Uint8Array(10_000_001)], "large.png");
  await expect(importWorldImage("world", file, false, new AbortController().signal)).rejects.toThrow("10 MB");
  expect(fetchImage).not.toHaveBeenCalled();
});
