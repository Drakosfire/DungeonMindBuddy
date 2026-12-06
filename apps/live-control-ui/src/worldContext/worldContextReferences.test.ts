import { expect, it } from "vitest";
import { sceneProse, worldContextReferences } from "./worldContextReferences";

it("removes explicit context inside layout slots while retaining inline Graph links", () => {
  const link = { type: "runbookReference", attrs: { refType: "graph-node", refId: "loc:edge", label: "Edge" } };
  const entry = { type: "paragraph", content: [{ type: "text", text: "Location: " }, link] };
  const prose = { type: "paragraph", content: [{ type: "text", text: "Follow the road to " }, link] };
  const row = { type: "pageRow", content: [{ type: "pageSlot", content: [entry, prose] }] };
  const scene = { bodyContent: [row], bodyText: "Location: Edge Follow the road to Edge" };

  expect(worldContextReferences(scene.bodyContent)).toContainEqual({
    nodeId: "loc:edge", label: "Edge", role: "Location", explicit: true,
  });
  expect(sceneProse(scene)).toEqual({
    bodyContent: [{ ...row, content: [{ type: "pageSlot", content: [prose] }] }],
    bodyText: "",
  });
});
