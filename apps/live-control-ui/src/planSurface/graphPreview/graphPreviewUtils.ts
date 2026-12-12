export function lineRangeLabel(lineStart?: number | null, lineEnd?: number | null): string {
  if (lineStart == null && lineEnd == null) return "lines n/a";
  if (lineStart != null && lineEnd != null && lineStart !== lineEnd) {
    return `lines ${lineStart}–${lineEnd}`;
  }
  return `line ${lineStart ?? lineEnd}`;
}
