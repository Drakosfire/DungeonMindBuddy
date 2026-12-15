import { expect, it } from "vitest";
import { readPdfCrop } from "./completePdfTextLines";

const region = { left: 0, top: 0, width: 0.5, height: 1 };
function run(text: string, left = 0, right = 0.25, endOfLine = true) {
  const center: [number, number] = [(left + right) / 2, 0.5];
  return { text, endOfLine, center, bounds: { left, right, top: 0, bottom: 1 }, hasExtent: right > left };
}

it("drops lines clipped at either end and recovers the full AC on a wider crop", () => {
  const first = run("Armor Class 1", 0, 0.25, false);
  const last = run("6", 0.5, 0.75);
  const items = [first, last, run("Hit Points 75")];
  expect(readPdfCrop(items, region)).toMatchObject({ lines: "\nHit Points 75", clipped: true });
  expect(readPdfCrop(items, { ...region, width: 1 })).toMatchObject({
    lines: "Armor Class 16\nHit Points 75", clipped: false,
  });
  expect(readPdfCrop([run("6", 0.5, 0.75, false), run(" ft.")], region).clipped).toBe(true);
});

it("warns on partial overlap beyond the midpoint but ignores edge contact", () => {
  const items = [run("Range 30 ft.", 0.4, 0.9)];
  expect(readPdfCrop(items, region)).toEqual({ captured: "", runs: [], lines: "", clipped: true });
  expect(readPdfCrop(items, { ...region, width: 0.4 }).clipped).toBe(false);
});

it("keeps blank separators, midpoint text and an unterminated final line distinct", () => {
  const items = [run("A"), run(" ", 0.8, 0.8), run("B", 0.25, 0.75), run("C", 0, 0.25, false)];
  const crop = readPdfCrop(items, region);
  expect(crop.lines).toBe("A\n \n\nC");
  expect(crop.captured).toBe("A\n \nB\nC");
  expect(crop.runs.map(item => item.text)).toEqual(["A", "B", "C"]);
  expect(readPdfCrop([run("A"), run("outside", 0.6, 1, false)], region))
    .toMatchObject({ lines: "A", clipped: false });
});
