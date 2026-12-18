import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { CSSProperties } from "react";
import type { ContentsEntry } from "./Contents";
import "./AdventureFlow.css";

export type AdventurePath = NonNullable<ContentsEntry["paths"]>[number];

const stepX = 260;
const stepY = 144;
const cardWidth = 192;
const cardHeight = 104;
const inset = 30;

/** Place scenes by authored route depth, with a stable fallback for islands and loops. */
export function layoutAdventureFlow(entries: readonly ContentsEntry[]) {
  const incoming = new Set(entries.flatMap(entry => entry.paths?.map(path => path.sceneId) ?? []));
  const byId = new Map(entries.map(entry => [entry.id, entry]));
  const columns = new Map<string, number>();
  const queue: string[] = [];
  const visit = (id: string, column: number) => {
    if (byId.has(id) && !columns.has(id)) {
      columns.set(id, column);
      queue.push(id);
    }
  };
  const drain = () => {
    for (let index = 0; index < queue.length; index++) {
      const id = queue[index];
      for (const path of byId.get(id)?.paths ?? []) visit(path.sceneId, columns.get(id)! + 1);
    }
    queue.length = 0;
  };
  // Resolve one connected route before advancing to the next root.
  for (const entry of entries) {
    if (incoming.has(entry.id)) continue;
    visit(entry.id, 0);
    drain();
  }
  for (const entry of entries) {
    visit(entry.id, 0);
    drain();
  }
  const rowByColumn = new Map<number, number>();
  const nodes = entries.map(entry => {
    const column = columns.get(entry.id)!;
    const row = rowByColumn.get(column) ?? 0;
    rowByColumn.set(column, row + 1);
    return { entry, x: inset + column * stepX, y: inset + row * stepY };
  });
  return {
    nodes,
    width: Math.max(0, ...rowByColumn.keys()) * stepX + cardWidth + inset * 2,
    height: Math.max(1, ...rowByColumn.values()) * stepY + inset,
  };
}

function lineStyle(x: number, y: number, endX: number, endY: number): CSSProperties {
  return { left: x, top: y, width: Math.hypot(endX - x, endY - y),
    transform: `rotate(${Math.atan2(endY - y, endX - x)}rad)` };
}

export function AdventureFlow({ cards = false, entries, selectedId, onSelect, onInsert, memoryKey }: {
  entries: readonly ContentsEntry[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  cards?: boolean;
  onInsert?: (path: AdventurePath) => void;
  memoryKey?: string;
}) {
  const [open, setOpen] = useState(false);
  const [zoom, setZoom] = useState(100);
  const [focusId, setFocusId] = useState<string | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const viewport = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const openingViewport = useRef<{ zoom: number; pan: { left: number; top: number } | null } | null>(null);
  const titleId = useId();
  useEffect(() => {
    if (!open || !dialog.current) return;
    if (!dialog.current.open) dialog.current.showModal();
    const view = viewport.current;
    if (!view) return;
    const saved = openingViewport.current;
    const scale = (saved?.zoom ?? 100) / 100;
    if (saved) {
      view.style.setProperty("--flow-zoom", String(scale));
      setZoom(saved.zoom);
    }
    if (saved?.pan) {
      view.scrollLeft = saved.pan.left;
      view.scrollTop = saved.pan.top;
    } else {
      const node = view.querySelector<HTMLElement>('[aria-pressed="true"]');
      if (node) {
        view.scrollLeft = Math.max(0, node.offsetLeft * scale - 30);
        view.scrollTop = Math.max(0, node.offsetTop * scale - 30);
      }
    }
  }, [open]);

  const layout = useMemo(() => {
    if (!open || !entries.length) return null;
    const result = layoutAdventureFlow(entries);
    return { ...result, byId: new Map(result.nodes.map(node => [node.entry.id, node])) };
  }, [open, entries]);
  const focused = (focusId === null ? undefined : layout?.byId.get(focusId)?.entry) ?? entries[0];
  const focusedId = focused?.id;
  const sceneMap = useMemo(() => {
    if (!layout) return null;
    const { nodes, width, height, byId } = layout;
    return (
      <div className="adventure-flow__map" style={{ width, height }}>
        {nodes.flatMap(({ entry, x, y }) => entry.paths?.flatMap(path => {
          const target = byId.get(path.sceneId);
          if (!target || target.entry.id === entry.id) return [];
          const forward = target.x > x;
          const startX = forward ? x + cardWidth : x;
          const endX = forward ? target.x : target.x + cardWidth;
          // Side-by-side paths use card sides. Paths within a column use the gaps between cards.
          const sameColumn = target.x === x;
          const down = target.y > y;
          return <span key={`${entry.id}:${path.optionId}:${path.targetId}`} aria-hidden="true"
            className="adventure-flow__connector" data-highlight={entry.id === focusedId || undefined}
            style={sameColumn
              ? lineStyle(x + cardWidth / 2, y + (down ? cardHeight : 0),
                x + cardWidth / 2, target.y + (down ? 0 : cardHeight))
              : lineStyle(startX, y + cardHeight / 2, endX, target.y + cardHeight / 2)} />;
        }) ?? [])}
        {nodes.map(({ entry, x, y }, index) => <button key={entry.id} type="button"
          className="adventure-flow__card" style={{ left: x, top: y, width: cardWidth, height: cardHeight }}
          aria-pressed={entry.id === focusedId} onClick={() => setFocusId(entry.id)}>
          <span>{index + 1}{entry.groupTitle ? ` · ${entry.groupTitle}` : ""}</span>
          <strong>{entry.title}</strong>
          {entry.current && <small>Current scene</small>}
        </button>)}
      </div>
    );
  }, [layout, focusedId]);

  if (!entries.length) return null;
  const close = () => {
    if (memoryKey && viewport.current) {
      try {
        const savedFocus = encodeURIComponent(focused.id);
        sessionStorage.setItem(memoryKey, `${viewport.current.scrollLeft},${viewport.current.scrollTop},${zoom},${savedFocus}`);
      }
      catch { /* Browser storage is optional. */ }
    }
    dialog.current?.close();
    setOpen(false);
    trigger.current?.focus();
  };
  return <>
    <button type="button" ref={trigger} className="adventure-flow-trigger" onClick={() => {
      let initialFocus = selectedId;
      openingViewport.current = null;
      setZoom(100);
      if (memoryKey) {
        try {
          const offset = sessionStorage.getItem(memoryKey);
          if (offset) {
            const [rawLeft, rawTop, rawZoom, savedFocus] = offset.split(",", 4);
            const [left, top, storedZoom] = [rawLeft, rawTop, rawZoom].map(Number);
            const restoredId = savedFocus ? decodeURIComponent(savedFocus) : null;
            const focusAvailable = restoredId !== null && entries.some(entry => entry.id === restoredId);
            if (focusAvailable) initialFocus = restoredId;
            openingViewport.current = {
              zoom: storedZoom >= 50 && storedZoom <= 125 ? storedZoom : 100,
              pan: (!restoredId || focusAvailable) && Number.isFinite(left) && Number.isFinite(top) ? { left, top } : null,
            };
          }
        } catch { /* Keep the current scene when the saved outline cannot be read. */ }
      }
      setFocusId(initialFocus);
      setOpen(true);
    }}>Flow outline</button>
    {open && <dialog className="adventure-flow" ref={dialog} aria-labelledby={titleId}
      onKeyDown={event => {
        if (event.key === "Escape") {
          event.preventDefault();
          event.stopPropagation();
          close();
        }
      }} onCancel={event => { event.preventDefault(); close(); }}>
      <header className="adventure-flow__header">
        <h2 id={titleId}>Adventure flow</h2>
        <div className="adventure-flow__controls">
          <label>Zoom <input type="range" min="50" max="125" step="5" value={zoom}
            onChange={event => {
              const next = Number(event.currentTarget.value);
              viewport.current?.style.setProperty("--flow-zoom", String(next / 100));
              setZoom(next);
            }} /> {zoom}%</label>
          <button type="button" autoFocus onClick={close}>Close outline</button>
        </div>
      </header>
      <div ref={viewport} className="adventure-flow__viewport" tabIndex={0} aria-label={cards ? "Card map" : "Scene map"}>
        {sceneMap}
      </div>
      <section className="adventure-flow__selection" aria-label={cards ? "Selected card" : "Selected scene"}>
        <h3>{focused.title}</h3>
        <button type="button" onClick={() => { close(); onSelect(focused.id); }}>{cards ? "Open card" : "Open scene card"}</button>
        {focused.paths?.length ? <ul aria-label="Authored paths">
          {focused.paths.map(path => <li key={`${path.optionId}:${path.targetId}`}>
            <button type="button" onClick={() => {
              setFocusId(path.sceneId);
              const position = layout?.byId.get(path.sceneId);
              if (position && viewport.current) viewport.current.scrollTo((position.x - inset) * zoom / 100, (position.y - inset) * zoom / 100);
            }}>{path.label} → {path.sceneTitle}</button>
            {onInsert && <button type="button" onClick={() => { close(); onInsert(path); }}>{cards ? "Insert card" : "Insert scene"}</button>}
          </li>)}
        </ul> : <p>No authored paths from this {cards ? "card" : "scene"}.</p>}
      </section>
    </dialog>}
  </>;
}
