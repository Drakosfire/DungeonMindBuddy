import { useEffect, useReducer } from "react";
import { useWorkspaceInventoryVersion } from "../workspaceLifecycle/workspaceInventoryChange";
import { AppChrome } from "../chrome/AppChrome";
import { interceptPrimaryNavigationClick } from "../chrome/appNavigation";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { WorldSelector } from "../selectedWorld/WorldSelector";
import { worldScopedSurfaceHref } from "../selectedWorld/worldSelectionNavigation";
import { homeContinuationKey, readHomeContinuation } from "./homeContinuation";
import woodlandInn from "./woodland-inn.webp";
import { starts, isWorkspaceStartRoute } from "../ui/WorkspaceStart";
import "./SignedInHome.css";

export function SignedInHome({ createWorld, requestedWorldId }: { createWorld: boolean; requestedWorldId: string | null }) {
  const auth = useHostedAuthStatus();
  const world = useSelectedWorld();
  const [, refresh] = useReducer(version => version + 1, 0);
  useEffect(() => {
    if (!auth.subject) return;
    const key = homeContinuationKey(auth.subject);
    const changed = (event: StorageEvent) => {
      if (event.key === key || event.key === null) refresh();
    };
    window.addEventListener("storage", changed);
    return () => window.removeEventListener("storage", changed);
  }, [auth.subject]);
  const remembered = auth.subject ? readHomeContinuation(auth.subject) : null;
  // A library deletion can change Continue while Home stays mounted.
  useWorkspaceInventoryVersion(remembered?.worldId ?? null);
  const continuation = requestedWorldId === null ? remembered
    : world.kind === "managed" && world.worldId === requestedWorldId
      ? {
        worldName: world.name,
        worldId: world.worldId,
        href: remembered?.worldId === world.worldId ? remembered.href : worldScopedSurfaceHref("/build", world.worldId),
      }
      : null;

  return <AppChrome activeRoute="index">
    <WorldWelcome createWorld={createWorld} continuation={continuation} />
  </AppChrome>;
}

export function WorldWelcome({ route, createWorld, continuation }: {
  route?: string;
  createWorld?: boolean;
  continuation?: { href: string; worldName: string; worldId?: string } | null;
}) {
  const [surface, title, prompt] = route && isWorkspaceStartRoute(route) ? starts[route]
    : [null, route ? "Open a World" : "Welcome back", null];
  return <main className={route ? "signed-in-home signed-in-home--workspace" : "signed-in-home"} aria-labelledby="signed-in-home-title">
    <img className="signed-in-home__art" src={woodlandInn} alt="" fetchPriority="high" />
    <div className="signed-in-home__welcome">
      {surface && <p className="signed-in-home__surface">{surface}</p>}
      <h1 id="signed-in-home-title">{title}</h1>
      {prompt && <p>{prompt}</p>}
      {continuation && <a className="signed-in-home__continue" href={continuation.href} onClick={interceptPrimaryNavigationClick}>
        <span aria-hidden="true">▶</span> Continue {continuation.worldName}
      </a>}
      {continuation?.worldId && <div key={continuation.worldId} className="signed-in-home__graph-links">
        <a className="signed-in-home__continue signed-in-home__sessions"
          href={worldScopedSurfaceHref("/graph", continuation.worldId) + "&view=sessions"} onClick={interceptPrimaryNavigationClick}>Open sessions in {continuation.worldName}</a>
        <a className="signed-in-home__continue signed-in-home__sessions"
          href={worldScopedSurfaceHref("/graph", continuation.worldId) + "&view=connections"} onClick={interceptPrimaryNavigationClick}>Explore connections</a>
      </div>}
      <WorldSelector homeActions selectionPath={route ? undefined : "/build"} creationPath="/build" openForCreation={createWorld} />
    </div>
  </main>;
}
