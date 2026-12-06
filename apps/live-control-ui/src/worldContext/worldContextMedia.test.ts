import { expect, it } from "vitest";
import { worldContextMaterial } from "./worldContextMedia";

it("projects authored maps and exact source links without elevating unrelated images", () => {
  const map = { type: "mediaImage", attrs: { assetId: "map-id", alt: "Old Bath House interior map" } };
  const portrait = { type: "mediaImage", attrs: { assetId: "portrait-id", alt: "Fellinor" } };
  const source = { type: "runbookReference", attrs: { refType: "citation", refId: "source-id", label: "Brin's account" } };
  const result = worldContextMaterial([
    { type: "paragraph", content: [portrait] },
    { type: "paragraph", content: [map, map, source] },
  ]);
  expect(result.maps).toEqual([{ type: "paragraph", content: [map] }]);
  expect(result.sources).toEqual([{ type: "paragraph", content: [source] }]);
});
