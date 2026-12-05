import { useLayoutEffect, useState } from "react";
import { rollFace } from "../tiptap/extensions/rollTable";
import { parseTableFence } from "./tableGrammar";
import "./inlinePreparedRoll.css";

function restoreRoll(key: string, source: string, sides: number): number | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(key) ?? "null");
    if (saved?.source === source && Number.isSafeInteger(saved.face) && saved.face >= 1 && saved.face <= sides) {
      return saved.face;
    }
  } catch { /* An unavailable or corrupt browser cache has no result to restore. */ }
  return null;
}

export function InlinePreparedRoll({ source, storageKey, slot }: {
  source: string;
  storageKey: string;
  slot: HTMLElement;
}) {
  const table = parseTableFence(source);
  const [face, setFace] = useState(() => restoreRoll(storageKey, source, table.die_sides));
  const [error, setError] = useState(false);
  const result = face === null ? undefined : table.rows.find(row => row.min <= face && face <= row.max);
  useLayoutEffect(() => {
    const rows = slot.parentElement?.querySelectorAll<HTMLTableRowElement>(":scope > table > tbody > tr[data-prepared-roll-row]");
    rows?.forEach(row => row.toggleAttribute("data-roll-result", row.dataset.preparedRollRow === result?.row_id));
    return () => rows?.forEach(row => row.removeAttribute("data-roll-result"));
  }, [slot, result?.row_id]);

  return <div className="inline-prepared-roll">
    <button type="button" title="This roll stays in this browser session" onClick={() => {
      try {
        const next = rollFace(table.die_sides);
        setFace(next);
        setError(false);
        try { sessionStorage.setItem(storageKey, JSON.stringify({ source, face: next })); }
        catch { /* The open card can still retain its result in memory. */ }
      } catch { setError(true); }
    }}>Roll d{table.die_sides}</button>
    <span role="status">{error ? "Could not roll the die." : result ? `Rolled ${face} · ${result.outcome}` : ""}</span>
  </div>;
}
