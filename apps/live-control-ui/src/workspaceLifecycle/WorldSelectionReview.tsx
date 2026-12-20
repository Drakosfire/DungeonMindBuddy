import { useEffect, useState } from "react";
import { authenticatedApiFetch } from "../api/liveApi";

const categories = {
  pages: "Pages", adventures: "Adventures", runbooks: "Runbooks", saved_versions: "Saved versions",
  sessions: "Sessions", encounters: "Encounters", conversations: "Conversations", turns: "Turns",
};

type Selection = ReadonlyMap<string, string>;

function describe(value: unknown): string | undefined {
  if (!value || typeof value !== "object") return;
  const parts = [];
  for (const [key, label] of Object.entries(categories)) {
    const count = (value as Record<string, unknown>)[key];
    if (typeof count !== "number" || !Number.isSafeInteger(count) || count < 0) return;
    if (count) parts.push(label + " " + count);
  }
  return parts.join(" · ") || "No items in these categories";
}

async function readCounts(ids: string[], signal: AbortSignal) {
  const counts = new Map<string, string>();
  // Keep each group within the collection body limit, including escaped IDs.
  for (let start = 0; start < ids.length && !signal.aborted;) {
    let group = ids.slice(start, start + 64);
    let body = JSON.stringify({world_ids: group});
    while (group.length && new TextEncoder().encode(body).length > 4096) {
      group = group.slice(0, Math.floor(group.length / 2));
      body = JSON.stringify({world_ids: group});
    }
    start += group.length || 1;
    if (!group.length) continue;
    try {
      const {response} = await authenticatedApiFetch("/api/live/world-containers/inventory", {
        method: "POST", headers: {"Content-Type": "application/json"}, body, signal,
      });
      if (!response.ok) continue;
      const result = await response.json();
      if (!result || typeof result !== "object" || Array.isArray(result)) continue;
      for (const id of group) {
        const label = describe(result[id]);
        if (label) counts.set(id, label);
      }
    } catch {
      // Keep failed groups unavailable while preserving independently verified groups.
    }
  }
  return counts;
}

function Inventory({selected}: {selected: Selection}) {
  const [counts, setCounts] = useState<Map<string, string>>();
  useEffect(() => {
    const controller = new AbortController();
    void readCounts([...selected.keys()], controller.signal).then(result => {
      if (!controller.signal.aborted) setCounts(result);
    });
    return () => controller.abort();
  }, [selected]);
  return <>
    <p role="status">{counts ? "Saved work only. Graph and files excluded." : "Counting saved work…"}</p>
    <ul>{Array.from(selected, ([id, name]) => <li key={id}>
      <strong>{name}</strong>{counts && <div>{counts.get(id) ?? "Counts unavailable"}</div>}
    </li>)}</ul>
  </>;
}

export function WorldSelectionReview({selected, hidden, hosted}: {
  selected: Selection; hidden: number; hosted: boolean;
}) {
  const [open, setOpen] = useState(false);
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{selected.size} selected{hidden > 0 && ` · ${hidden} outside this view`}</summary>
    {open && (hosted ? <Inventory key={JSON.stringify([...selected.keys()])} selected={selected} />
      : <ul>{Array.from(selected, ([id, name]) => <li key={id}>{name}</li>)}</ul>)}
  </details>;
}
