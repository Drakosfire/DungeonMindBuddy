import { describe, expect, it } from "vitest";

import { planLocationOverridesFromSearch } from "./planSurfaceConfig";

describe("planSurfaceConfig", () => {
  it("parses memory session overrides from search", () => {
    expect(planLocationOverridesFromSearch("?session=24")).toEqual({
      memorySession: 24,
    });
    expect(planLocationOverridesFromSearch("")).toEqual({
      memorySession: null,
    });
    expect(planLocationOverridesFromSearch("?documentId=abc")).toEqual({
      memorySession: null,
    });
  });
});
