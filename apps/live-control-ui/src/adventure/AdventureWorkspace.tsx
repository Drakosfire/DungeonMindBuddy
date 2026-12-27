import { AppChrome } from "../chrome/AppChrome";
import { deferredComponent } from "../ui/deferredComponent";
import { LooseEndsLauncher } from "./looseEnds/LooseEndsLauncher";

const PrepWorkspace = deferredComponent(
  () => import("../planSurface/PlanSurfacePage").then(module => ({ default: module.PlanWorkspace })),
  "Prep",
  { reloadAfterLoadFailure: true },
);
const RunWorkspace = deferredComponent(
  () => import("../playSurface/PlaySurfacePage").then(module => ({ default: module.RunWorkspace })),
  "Run",
  { reloadAfterLoadFailure: true },
);

export const adventureModes = { plan: PrepWorkspace, play: RunWorkspace };

export function AdventureWorkspace({ route, admitted }: { route: keyof typeof adventureModes; admitted: boolean }) {
  const Mode = adventureModes[route];
  return <AppChrome
    activeRoute={route}
    contextScope={{ surfaceId: route, admitted }}
    workspaceLayout={route === "plan" ? "bounded" : "content"}
  >
    {!admitted ? <main className="app-status" role="status">Verifying page selection…</main>
      : <><Mode /><LooseEndsLauncher /></>}
  </AppChrome>;
}
