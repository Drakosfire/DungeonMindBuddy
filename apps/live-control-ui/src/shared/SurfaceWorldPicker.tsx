import { watchWorldCatalog } from "../selectedWorld/worldCatalogChange";
import { useEffect, useState } from "react";
import { listWorldContainers } from "../api/liveApi";
import type { WorldContainerRecord } from "../api/types";
import { adventureHref, interceptPrimaryNavigationClick } from "../chrome/appNavigation";
import "./SurfaceWorldPicker.css";

/** Read-only entry point: choosing a World navigates without creating or changing saved work. */
type WorldPickerProps = { surface: "plan" | "play"; onSelect?: never }
  | { surface?: never; onSelect: (world: WorldContainerRecord) => void };

export function SurfaceWorldPicker({ surface, onSelect }: WorldPickerProps) {
  const [worlds, setWorlds] = useState<WorldContainerRecord[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => watchWorldCatalog(() => setAttempt(value => value + 1)), []);
  useEffect(() => {
    let cancelled = false;
    setStatus("loading");
    void listWorldContainers().then(result => {
      if (!cancelled) { setWorlds(result.records); setStatus("ready"); }
    }).catch(() => { if (!cancelled) setStatus("error"); });
    return () => { cancelled = true; };
  }, [attempt]);
  return <section className="surface-world-picker" aria-label="Choose your World">
    <h2>Choose your World</h2>
    {surface && <p>{surface === "plan" ? "Find your saved Adventures, or prepare your next session." : "See its saved sessions, or open an Adventure to start your next game."}</p>}
    {status === "loading" ? <p role="status">Loading Worlds…</p> : null}
    {status === "error" ? <div role="alert"><p>Worlds could not be loaded.</p><button onClick={() => setAttempt(value => value + 1)}>Retry World list</button></div> : null}
    {status === "ready" && worlds.length === 0 ? <p>No Worlds yet. <a href="/build">Create your World in Build</a>.</p> : null}
    {status === "ready" ? <ul className="surface-world-list">{worlds.map(world => <li key={world.world_id}>
      {onSelect ? <button type="button" onClick={() => onSelect(world)}>{world.name}</button> :
      <a onClick={interceptPrimaryNavigationClick} href={adventureHref(surface === "plan" ? "prep" : "run", new URLSearchParams(surface === "plan" ? {world:world.world_id} : {world:world.world_id,choose:"1"}))}><strong>{world.name}</strong><span>{surface === "plan" ? "Open Adventures →" : "Open sessions →"}</span></a>}
    </li>)}</ul> : null}
  </section>;
}
