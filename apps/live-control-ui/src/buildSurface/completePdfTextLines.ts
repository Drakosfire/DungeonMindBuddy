type Bounds = { left: number; right: number; top: number; bottom: number };
type ProjectedRun = {
  text: string;
  endOfLine: boolean;
  center: [number, number];
  bounds: Bounds;
  hasExtent: boolean;
};

export function readPdfCrop(
  items: ProjectedRun[],
  region: { left: number; top: number; width: number; height: number },
) {
  const right = region.left + region.width;
  const bottom = region.top + region.height;
  const runs: (Bounds & { text: string })[] = [];
  let captured = "";
  const lines: string[] = [];
  let line = "";
  let touched = false;
  let incomplete = false;
  let clipped = false;

  for (const { text, endOfLine, center: [x, y], bounds, hasExtent } of items) {
    // The transcription uses midpoints. Structured fields need whole lines.
    const included = x >= region.left && x <= right && y >= region.top && y <= bottom;
    captured += included ? text : " ";
    if (text.trim()) {
      if (included) runs.push({ text, ...bounds });
      const complete = hasExtent && bounds.left >= region.left && bounds.right <= right
        && bounds.top >= region.top && bounds.bottom <= bottom;
      incomplete ||= !complete;
      touched ||= complete || (hasExtent && bounds.right > region.left && bounds.left < right
        && bounds.bottom > region.top && bounds.top < bottom);
      clipped ||= touched && incomplete;
    }
    if (!incomplete) line += text;
    if (endOfLine) {
      captured += "\n";
      lines.push(incomplete ? "" : line);
      line = "";
      incomplete = touched = false;
    }
  }
  if (!incomplete && line) lines.push(line);
  return { runs, captured: captured.trim(), lines: lines.join("\n"), clipped };
}
