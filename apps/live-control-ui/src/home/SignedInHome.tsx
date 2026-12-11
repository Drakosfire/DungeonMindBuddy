import { AppChrome } from "../chrome/AppChrome";
import { interceptPrimaryNavigationClick } from "../chrome/appNavigation";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { WorldSelector } from "../selectedWorld/WorldSelector";
import { worldScopedSurfaceHref } from "../selectedWorld/worldSelectionNavigation";
import { readHomeContinuation } from "./homeContinuation";
import woodlandInn from "./woodland-inn.webp";
import "./SignedInHome.css";

export function SignedInHome({ createWorld, requestedWorldId }: { createWorld: boolean; requestedWorldId: string | null }) {
  const auth = useHostedAuthStatus();
  const world = useSelectedWorld();
  const remembered = auth.subject ? readHomeContinuation(auth.subject) : null;
  const continuation = requestedWorldId === null ? remembered
    : world.kind === "managed" && world.worldId === requestedWorldId
      ? {
        worldName: world.name,
        href: remembered?.worldId === world.worldId ? remembered.href : worldScopedSurfaceHref("/build", world.worldId),
      }
      : null;

  return <AppChrome activeRoute="index">
    <main className="signed-in-home" aria-labelledby="signed-in-home-title">
      <img className="signed-in-home__art" src={woodlandInn} alt="" fetchPriority="high" />
      <div className="signed-in-home__welcome">
        <h1 id="signed-in-home-title">Welcome back</h1>
        {continuation && <a className="signed-in-home__continue" href={continuation.href} onClick={interceptPrimaryNavigationClick}>
          <span aria-hidden="true">▶</span> Continue {continuation.worldName}
        </a>}
        <WorldSelector homeActions selectionPath="/build" creationPath="/build" openForCreation={createWorld} />
      </div>
    </main>
  </AppChrome>;
}
