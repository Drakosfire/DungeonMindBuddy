import { AppChrome } from "../chrome/AppChrome";
import { deferredComponent } from "../ui/deferredComponent";

const PrepWorkspace = deferredComponent(
  () => import("../planSurface/PlanSurfacePage").then(module => ({ default: module.PlanWorkspace })),
  "Prep",
);
const RunWorkspace = deferredComponent(
  () => import("../playSurface/PlaySurfacePage").then(module => ({ default: module.RunWorkspace })),
  "Run",
);

export function AdventureWorkspace({ route, admitted }: { route: "plan" | "play"; admitted: boolean }) {
  return <AppChrome
    activeRoute={route}
    contextScope={{ surfaceId: route, admitted }}
    workspaceLayout={route === "plan" ? "bounded" : "content"}
  >
    {!admitted ? <main className="app-status" role="status">Verifying page selection…</main>
      : route === "plan" ? <PrepWorkspace /> : <RunWorkspace />}
  </AppChrome>;
}
