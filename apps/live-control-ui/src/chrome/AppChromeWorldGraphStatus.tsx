import { useState } from "react";
import { LoadedWorldGraphExplorer } from "../graphLens/LoadedWorldGraphExplorer";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import type { AppRouteKey } from "./appChromeConfig";

/** Graph targets its loaded canvas; other surfaces retain the published Graph browser. */
export function AppChromeWorldGraphStatus({ activeRoute = "surface" }: { activeRoute?: AppRouteKey } = {}) {
  const world = useSelectedWorld();
  if (activeRoute === "index") return null;
  if (activeRoute === "graph") {
    if (world.kind !== "managed") return null;
    return <GraphCanvasFocus key={world.worldId} worldName={world.name} />;
  }
  return <LoadedWorldGraphExplorer compact />;
}


function GraphCanvasFocus({ worldName }: { worldName: string }) {
  const [notice, setNotice] = useState(false);
  return <>
    <button className="app-world-graph-status__trigger" data-testid="app-chrome-world-graph-status"
      type="button" aria-label={`Focus graph for ${worldName}`}
      title={`Focus the graph canvas for ${worldName}`}
      onClick={() => {
        const canvas = document.getElementById("loaded-native-graph-canvas");
        if (!canvas) { setNotice(true); return; }
        setNotice(false);
        canvas.focus();
      }}>
      <svg className="app-world-graph-status__glyph" viewBox="0 0 16 14" width="14" height="12" aria-hidden="true" focusable="false">
        <line className="app-world-graph-status__edge" x1="8" y1="3" x2="3" y2="11" />
        <line className="app-world-graph-status__edge" x1="8" y1="3" x2="13" y2="11" />
        <line className="app-world-graph-status__edge" x1="3" y1="11" x2="13" y2="11" />
        <circle className="app-world-graph-status__node" cx="8" cy="3" r="2" />
        <circle className="app-world-graph-status__node" cx="3" cy="11" r="2" />
        <circle className="app-world-graph-status__node" cx="13" cy="11" r="2" />
      </svg><span>Focus graph</span>
    </button>
    {notice && <span className="app-world-graph-status__notice" role="status">Couldn’t focus the canvas. Check the Graph page for loading or errors.</span>}
  </>;
}
