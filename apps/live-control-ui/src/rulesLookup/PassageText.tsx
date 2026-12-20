// The ingestion grid is a small XML-compatible subset. Rebuild only its
// structure and text. Keep the original passage visible on any mismatch.
export function PassageText({text}: {text: string}) {
  const start = text.indexOf('<table>');
  if (start < 0 || !text.endsWith('</table>')) return <>{text}</>;
  const grid = text.slice(start);
  if (/<(?!\/?(?:table|tbody|tr|th|td)\b)/.test(grid)) return <>{text}</>;
  const table = new DOMParser().parseFromString(grid, 'application/xml').documentElement;
  const children = (node: Element) => Array.from(node.children);
  const structure = (node: Element, tag: string) =>
    node.tagName === tag && !node.attributes.length && node.children.length > 0 &&
    Array.from(node.childNodes).every(n => n.nodeType === 1 || !n.textContent?.trim());
  if (!structure(table, 'table') || table.children.length !== 1 ||
      !structure(table.children[0], 'tbody')) return <>{text}</>;
  const rows = children(table.children[0]);
  if (rows.some(row => !structure(row, 'tr') || children(row).some(cell =>
    !['th','td'].includes(cell.tagName) || cell.children.length ||
    Array.from(cell.attributes).some(attr => !['rowspan','colspan'].includes(attr.name) ||
      !/^[1-9]\d?$/.test(attr.value))
  ))) return <>{text}</>;
  return <>{text.slice(0, start)}
    <div className="lawyer-grid" role="region" aria-label="Source table" tabIndex={0}>
      <table><tbody>{rows.map((row, r) => <tr key={r}>{children(row).map((cell, c) => {
        const Cell = cell.tagName === 'th' ? 'th' : 'td';
        return <Cell key={c} rowSpan={Number(cell.getAttribute('rowspan') ?? 1)}
          colSpan={Number(cell.getAttribute('colspan') ?? 1)}>{cell.textContent}</Cell>;
      })}</tr>)}</tbody></table>
    </div>
  </>;
}
