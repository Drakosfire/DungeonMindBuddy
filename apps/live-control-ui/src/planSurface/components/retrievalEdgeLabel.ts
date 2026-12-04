type Point = { x: number; y: number }
type Bounds = { left: number; right: number; top: number; bottom: number }

/** Route a short hop through a readable label span without moving either node. */
export function retrievalEdgeLabel(start: Point, end: Point, control: Point, phrase: string,
  bounds: Bounds, viewport: { width: number; height: number } | null, nodes: readonly Point[]) {
  const width = bounds.right - bounds.left
  const height = bounds.bottom - bounds.top
  const scale = viewport ? Math.min(viewport.width / width, viewport.height / height) : 1
  const fontSize = Math.max(9, 12 / (scale || 1))
  const unit = fontSize * .64
  const capacity = Math.max(1, Math.floor((width - 24) / unit))
  const characters = Array.from(phrase)
  const text = characters.length > capacity ? characters.slice(0, capacity - 1).join('') + '…' : phrase
  const textLength = Math.min(width - 24, Array.from(text).length * unit)
  const span = textLength + 12
  const backward = end.x < start.x || end.x === start.x && end.y < start.y
  const head = backward ? end : start
  const tail = backward ? start : end

  const safeVerticalBounds = Math.min(start.y, end.y, control.y) >= bounds.top + fontSize * 1.8
    && Math.max(start.y, end.y, control.y) <= bounds.bottom - fontSize
  const safeHorizontalBounds = Math.min(start.x, end.x, control.x) >= bounds.left + fontSize * 1.8
    && Math.max(start.x, end.x, control.x) <= bounds.right - fontSize * 1.8
  if (safeVerticalBounds && safeHorizontalBounds && Math.hypot(end.x - start.x, end.y - start.y) >= span) {
    return { text, fontSize, textLength, path: undefined,
      labelPath: `M ${head.x} ${head.y} Q ${control.x} ${control.y} ${tail.x} ${tail.y}` }
  }

  const centerX = Math.max(bounds.left + span / 2 + 6,
    Math.min(bounds.right - span / 2 - 6, (start.x + end.x) / 2))
  const left = centerX - span / 2
  const right = centerX + span / 2
  const y = (start.y + end.y) / 2
  const distance = Math.max(35, fontSize * 2.6)
  const above = Math.max(bounds.top + fontSize * 1.8, y - distance)
  const below = Math.min(bounds.bottom - fontSize, y + distance)
  const interference = (row: number) => nodes.filter(node =>
    node.x > left - 20 && node.x < right + 20 && Math.abs(node.y - row) < fontSize + 19).length
  const row = interference(above) <= interference(below) ? above : below
  const entry = backward ? right : left
  const exit = backward ? left : right
  return {
    text, fontSize, textLength,
    path: `M ${start.x} ${start.y} Q ${entry} ${start.y} ${entry} ${row} L ${exit} ${row} Q ${exit} ${end.y} ${end.x} ${end.y}`,
    labelPath: `M ${left} ${row} L ${right} ${row}`,
  }
}
