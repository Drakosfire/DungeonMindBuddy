import { describe, expect, it } from "vitest";

import { lineRangeLabel } from "./graphPreviewUtils";

describe("lineRangeLabel", () => {
  it.each([
    [null, undefined, "lines n/a"],
    [3, null, "line 3"],
    [undefined, 5, "line 5"],
    [7, 7, "line 7"],
    [7, 12, "lines 7–12"],
  ] as const)("formats evidence bounds %s and %s", (start, end, expected) => {
    expect(lineRangeLabel(start, end)).toBe(expected);
  });
});
