/** Shared visual primitives for Graph circles and read-only graph previews. */
export function shortLabel(value: string, limit: number): string {
  return value.length > limit ? `${value.slice(0, limit - 1)}…` : value;
}

export function GraphCircleGlyph({ center, radius, kind, name, showLabels, fullCorpus }: {
  center: number
  radius: number
  kind: string
  name: string
  showLabels: boolean
  fullCorpus: boolean
}) {
  // Keep both lines near the widest chord of small bubbles.
  const compact = fullCorpus && radius < 32;
  const nameOffset = compact ? Math.round(radius * 0.35) : 17;
  const kindLimit = Math.max(7, Math.floor(radius / 3.4));
  const nameLimit = Math.max(7, Math.floor(radius / 4));
  return <>
    <circle className="world-graph-canvas__node-circle" cx={center} cy={center} r={radius} />
    {showLabels && <>
      <text className="world-graph-canvas__node-kind" textAnchor="middle"
        style={fullCorpus ? { fontSize: Math.min(11, Math.max(8, radius * 0.25)) } : undefined}
        x={center} y={center - (compact ? 4 : 5)}
        textLength={compact && radius < 24 && kind.length >= 5 ? radius * 1.45 : undefined} lengthAdjust="spacingAndGlyphs">
        {shortLabel(kind, kindLimit)}
      </text>
      <text className="world-graph-canvas__node-name" textAnchor="middle"
        style={fullCorpus ? { fontSize: Math.min(15, Math.max(9, radius * 0.35)) } : undefined}
        x={center} y={center + nameOffset}
        textLength={compact && name.length >= 5 ? Math.min(36, radius * 1.55) : undefined} lengthAdjust="spacingAndGlyphs">
        {shortLabel(name, nameLimit)}
      </text>
    </>}
  </>;
}
