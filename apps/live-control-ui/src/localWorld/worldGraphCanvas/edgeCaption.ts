/** Display-only formatting. Never use this string as a predicate identifier. */
export function predicatePhrase(predicate: string): string {
  return predicate.replace(/_/g, " ");
}

export interface CaptionBounds { left: number; top: number; right: number; bottom: number }
export function overlaps(a: CaptionBounds, b: CaptionBounds): boolean {
  return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
}

const placements = [[.5, 8], [.35, 8], [.65, 8], [.2, 8], [.8, 8], [.5, -8]] as const;
type CaptionCircle = { x: number; y: number; radius: number };

type EdgeCaption = {
  text: string; x: number; y: number; width: number; height: number;
  length: number; radians: number; angle: number; bounds: CaptionBounds;
};

/** The canvas owns these quadratic/cubic paths. Sample their middle, without DOM measurements. */
export function edgeCaption(path: string, predicate: string, scale = 1, blocked?: (candidate: EdgeCaption) => boolean) {
  const v = path.match(/-?\d+(?:\.\d+)?(?:e[+-]?\d+)?/gi)?.map(Number) ?? [];
  const cubic = path.includes(" C ");
  if (v.length !== (cubic ? 8 : 6) || v.some(n => !Number.isFinite(n))) return null;
  const point = (t: number) => {
    const s = 1 - t;
    return cubic
      ? { x: s ** 3 * v[0] + 3 * s * s * t * v[2] + 3 * s * t * t * v[4] + t ** 3 * v[6], y: s ** 3 * v[1] + 3 * s * s * t * v[3] + 3 * s * t * t * v[5] + t ** 3 * v[7] }
      : { x: s * s * v[0] + 2 * s * t * v[2] + t * t * v[4], y: s * s * v[1] + 2 * s * t * v[3] + t * t * v[5] };
  };
  let length = 0, previous = point(0);
  for (let i = 1; i <= 32; i++) { const next = point(i / 32); length += Math.hypot(next.x - previous.x, next.y - previous.y); previous = next; }
  if (length < 12 + 28 * scale) return null;
  const phrase = predicatePhrase(predicate);
  const glyphWidth = (character: string) => /[^\u0000-\u024f]/u.test(character) ? 12 : /[il .,:;]/.test(character) ? 4 : /[MW@]/.test(character) ? 11 : 7;
  if (!phrase.trim()) return null;
  const chars = Array.from(phrase);
  // Prefer sliding along the original side. Only flip at the widest span.
  for (const [fraction, offset] of placements) {
    const available = Math.max(0, length * 2 * Math.min(fraction, 1 - fraction) - 12) / scale;
    if (available < 28) continue;
    const center = point(fraction), before = point(fraction - .01), after = point(fraction + .01);
    let angle = Math.atan2(after.y - before.y, after.x - before.x);
    // Only the text turns upright. The path and its target arrowhead never reverse.
    if (angle > Math.PI / 2) angle -= Math.PI;
    if (angle < -Math.PI / 2) angle += Math.PI;
    let text = "", width = 0;
    for (const char of chars.slice(0, 64)) { if (width + glyphWidth(char) + 12 > available) break; text += char; width += glyphWidth(char); }
    if (Array.from(text).length < chars.length) { text = text.trimEnd() + "…"; width += 12; }
    width = (width + 8) * scale;
    const height = 20 * scale;
    const x = center.x + Math.sin(angle) * offset * scale, y = center.y - Math.cos(angle) * offset * scale;
    const halfWidth = (Math.abs(Math.cos(angle)) * width + Math.abs(Math.sin(angle)) * height) / 2;
    const halfHeight = (Math.abs(Math.sin(angle)) * width + Math.abs(Math.cos(angle)) * height) / 2;
    const candidate = { text, x, y, width, height, length, radians: angle, angle: angle * 180 / Math.PI,
      bounds: { left: x - halfWidth, right: x + halfWidth, top: y - halfHeight, bottom: y + halfHeight } };
    if (!blocked?.(candidate)) return candidate;
  }
  return null;
}

/** Rectangle/circle intersection in caption-local coordinates avoids treating round bubbles as square obstacles. */
export function intersectsCaption(caption: EdgeCaption) {
  const cosine = Math.cos(caption.radians);
  const sine = Math.sin(caption.radians);
  const halfWidth = caption.width / 2;
  const halfHeight = caption.height / 2;
  return (circle: CaptionCircle) => {
    const dx = circle.x - caption.x, dy = circle.y - caption.y;
    const x = cosine * dx + sine * dy;
    const y = -sine * dx + cosine * dy;
    const outsideX = Math.max(0, Math.abs(x) - halfWidth);
    const outsideY = Math.max(0, Math.abs(y) - halfHeight);
    return outsideX ** 2 + outsideY ** 2 < (circle.radius + 2) ** 2;
  };
}

type CaptionObstacle = { bounds: CaptionBounds; circle?: CaptionCircle };

const OBSTACLE_CELL_SIZE = 128;
const MAX_OBSTACLE_CELLS = 256;

function obstacleCells(bounds: CaptionBounds): string[] | null {
  const left = Math.floor(bounds.left / OBSTACLE_CELL_SIZE);
  const right = Math.floor(bounds.right / OBSTACLE_CELL_SIZE);
  const top = Math.floor(bounds.top / OBSTACLE_CELL_SIZE);
  const bottom = Math.floor(bounds.bottom / OBSTACLE_CELL_SIZE);
  if (![left, right, top, bottom].every(Number.isSafeInteger)
      || right < left || bottom < top
      || (right - left + 1) * (bottom - top + 1) > MAX_OBSTACLE_CELLS) return null;

  const keys: string[] = [];
  for (let x = left; x <= right; x++) {
    for (let y = top; y <= bottom; y++) keys.push(`${x}:${y}`);
  }
  return keys;
}

/** Use local bounds to select possible blockers, then apply the exact collision predicate. */
export function createCaptionObstacles(
  circles: readonly CaptionCircle[], nodeBounds: readonly CaptionBounds[], captionCount: number,
) {
  // Selected connections usually need only a few captions. Avoid building a grid
  // until the potential collision work makes it worthwhile.
  if (captionCount * (circles.length + nodeBounds.length + captionCount) < 200_000) {
    const captions: CaptionBounds[] = [];
    return {
      addCaption(bounds: CaptionBounds) {
        captions.push(bounds);
      },
      blocks(caption: EdgeCaption) {
        return captions.some(bounds => overlaps(bounds, caption.bounds))
          || nodeBounds.some(bounds => overlaps(bounds, caption.bounds))
          || circles.some(intersectsCaption(caption));
      },
    };
  }

  const cells = new Map<string, CaptionObstacle[]>();
  const all: CaptionObstacle[] = [];
  const unindexed: CaptionObstacle[] = [];

  function add(obstacle: CaptionObstacle) {
    all.push(obstacle);
    const keys = obstacleCells(obstacle.bounds);
    if (!keys) {
      unindexed.push(obstacle);
      return;
    }
    for (const key of keys) {
      const existing = cells.get(key);
      if (existing) existing.push(obstacle);
      else cells.set(key, [obstacle]);
    }
  }

  for (const bounds of nodeBounds) add({ bounds });
  for (const circle of circles) {
    const r = Math.abs(circle.radius + 2);
    add({ circle, bounds: {
      left: circle.x - r, top: circle.y - r,
      right: circle.x + r, bottom: circle.y + r,
    } });
  }

  return {
    addCaption(bounds: CaptionBounds) {
      add({ bounds });
    },
    blocks(caption: EdgeCaption) {
      const intersectsCircle = intersectsCaption(caption);
      const collision = (obstacle: CaptionObstacle) => obstacle.circle
        ? intersectsCircle(obstacle.circle) : overlaps(obstacle.bounds, caption.bounds);
      const keys = obstacleCells(caption.bounds);
      if (!keys) return all.some(collision);
      return unindexed.some(collision) || keys.some(key => cells.get(key)?.some(collision));
    },
  };
}
