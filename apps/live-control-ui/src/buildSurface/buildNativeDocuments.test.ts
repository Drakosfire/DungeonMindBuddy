import { beforeEach, expect, it, vi } from "vitest";
import { readBuildNativeDocument } from "./buildNativeDocuments";

const api = vi.hoisted(() => ({ getNativeSourceCatalog: vi.fn(), readNativeSourceDocument: vi.fn() }));
vi.mock("../api/liveApi", () => api);

beforeEach(() => vi.clearAllMocks());

it.each([
  ["elderwyld", "saved", true],
  ["elderwyld", "different", false],
  ["foreign", "saved", false],
] as const)("opens only the expected World and source revision (%s, %s)", async (world, revision, matches) => {
  api.readNativeSourceDocument.mockResolvedValue({
    schema: "dmb_native_source_document_v1", title: "Session recap",
    scope: { managed_world_id: world, scope_mode: "world", campaign_id: null },
    source: { status: "available", source_revision_id: revision, body_text: "# Session notes" },
  });
  const signal = new AbortController().signal;
  const result = readBuildNativeDocument("elderwyld", "saved", signal);
  if (matches) {
    await expect(result).resolves.toEqual({ title: "Session recap", markdown: "# Session notes" });
  } else {
    await expect(result).rejects.toThrow("The exact document revision is unavailable.");
  }
  expect(api.readNativeSourceDocument).toHaveBeenCalledExactlyOnceWith("elderwyld", "saved", signal);
  expect(api.getNativeSourceCatalog).not.toHaveBeenCalled();
});
