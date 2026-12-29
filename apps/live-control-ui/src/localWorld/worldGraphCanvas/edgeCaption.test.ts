import { describe, expect, it } from "vitest";
import { createCaptionObstacles, edgeCaption, intersectsCaption, overlaps, predicatePhrase, type CaptionBounds } from "./edgeCaption";

describe("arrow phrases", () => {
  it("formats only underscores without inventing predicate semantics", () => {
    expect(predicatePhrase("travels_to")).toBe("travels to");
    expect(predicatePhrase("custom:knows_about")).toBe("custom:knows about");
    expect(predicatePhrase("not_associated_with")).toBe("not associated with");
  });
  it.each(["M 0 0 Q 200 0 400 0", "M 400 0 Q 200 0 0 0", "M 0 0 Q 0 200 0 400", "M 0 400 Q 0 200 0 0", "M 0 0 C 250 -150 250 150 0 100"])("keeps phrases upright on %s", path => {
    const label = edgeCaption(path, "travels_to")!;
    expect(label.angle).toBeGreaterThanOrEqual(-90);
    expect(label.angle).toBeLessThanOrEqual(90);
    expect(label.text).toBe("travels to");
    expect(Object.values(label.bounds).every(Number.isFinite)).toBe(true);
  });
  it("bounds long phrases, preserves Unicode code points and declines tiny gaps", () => {
    expect(edgeCaption("M 0 0 Q 10 0 20 0", "travels_to")).toBeNull();
    const result = edgeCaption("M 0 0 Q 80 0 160 0", "🌍".repeat(50))!;
    expect(result.text).toMatch(/^🌍+…$/u);
    expect(result.text.length).toBeLessThan(50);
  });
  it("uses the other side only if sliding fails and skips fully blocked arrows", () => {
    const path = "M 0 0 Q 200 0 400 0";
    const above = { left: 0, right: 400, top: -40, bottom: -4 };
    const label = edgeCaption(path, "travels_to", 1, candidate => overlaps(above, candidate.bounds));
    expect(label).toMatchObject({ x: 200, y: 8, text: "travels to" });
    expect(edgeCaption(path, "travels_to", 1, () => true)).toBeNull();
  });
  it("detects overlapping caption rectangles", () => {
    expect(overlaps({ left: 0, top: 0, right: 20, bottom: 20 }, { left: 10, top: 10, right: 30, bottom: 30 })).toBe(true);
    expect(overlaps({ left: 0, top: 0, right: 20, bottom: 20 }, { left: 21, top: 0, right: 30, bottom: 20 })).toBe(false);
  });
});

describe("caption obstacle index", () => {
  it("preserves caption placement around negative coordinates, bubbles, cards, and earlier captions", () => {
    const circles = [
      { x: -140, y: -18, radius: 27 },
      { x: 120, y: -40, radius: 29 },
      { x: 310, y: 14, radius: 48 },
    ];
    const boxes: CaptionBounds[] = [
      { left: -340, top: -68, right: -200, bottom: -20 },
      { left: 80, top: 70, right: 140, bottom: 110 },
    ];
    const index = createCaptionObstacles(circles, boxes, 500);
    let placed = 0;
    for (let i = -8; i < 8; i += 1) {
      const path = `M -450 ${i * 24} C -140 ${i * 18} 180 ${i * 27} 460 ${i * 23}`;
      const expected = edgeCaption(path, "dungeonbuddy:travelled_with", 1.2, candidate =>
        boxes.some(box => overlaps(box, candidate.bounds)) || circles.some(intersectsCaption(candidate)));
      const actual = edgeCaption(path, "dungeonbuddy:travelled_with", 1.2, index.blocks);
      expect(actual).toEqual(expected);
      if (expected) {
        placed += 1;
        boxes.push(expected.bounds);
        index.addCaption(actual!.bounds);
      }
    }
    expect(placed).toBeGreaterThan(1);
  });

  it("keeps oversized obstacle and query bounds in collision checks", () => {
    const label = edgeCaption("M 0 0 Q 150 0 300 0", "travels_to")!;
    const wideBounds = { ...label.bounds, left: -1e7, right: 1e7 };
    const index = createCaptionObstacles([], [wideBounds], 500);
    expect(index.blocks(label)).toBe(true);

    const distantBounds = { left: 9999, top: label.bounds.top, right: 10001, bottom: label.bounds.bottom };
    const distant = createCaptionObstacles([], [distantBounds], 500);
    expect(distant.blocks({ ...label, bounds: wideBounds })).toBe(true);
  });

  it("excludes distant bubbles from exact checks on a large canvas", () => {
    let checks = 0;
    const circles = Array.from({ length: 3142 }, (_, i) => ({
      x: i === 0 ? 150 : 1000 + (i % 80) * 180,
      y: i === 0 ? -65 : 1000 + Math.floor(i / 80) * 180,
      get radius() { checks += 1; return 8; },
    }));
    const caption = edgeCaption("M 0 0 Q 150 0 300 0", "travels_to")!;

    checks = 0;
    expect(circles.some(intersectsCaption(caption))).toBe(false);
    expect(checks).toBe(3142);
    checks = 0;
    const sparse = createCaptionObstacles(circles, [], 1);
    expect(checks).toBe(0);
    expect(sparse.blocks(caption)).toBe(false);
    expect(checks).toBe(3142);

    const index = createCaptionObstacles(circles, [], 80);
    checks = 0;
    expect(index.blocks(caption)).toBe(false);
    expect(checks).toBe(1);
  });
});
