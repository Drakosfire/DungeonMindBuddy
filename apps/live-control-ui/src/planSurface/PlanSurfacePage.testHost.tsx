import { AppChrome } from "../chrome/AppChrome";
import { PlanWorkspace } from "./PlanSurfacePage";

export function PlanSurfacePage() {
  return <AppChrome activeRoute="plan" workspaceLayout="bounded"><PlanWorkspace /></AppChrome>;
}
